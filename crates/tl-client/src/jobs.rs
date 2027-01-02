//! Turns the server's job cards into what the job board shows. The words come from `data/`.

use serde::Deserialize;
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::path::Path;
use std::time::Instant;
use tl_core::{msg::{GameEvent, JobCard}, person::ToolHead, Pose};
use tl_sim::cabin::{cabin, ship_spec};
use tl_jobs::{marks::{next, By, Mark}, twists::Twist, Content, Goal, JobDef, Verb, Work};

#[derive(Default)]
pub struct Jobs {
    content: Content,
    /// Character id to name.
    names: BTreeMap<String, String>,
    offers: Vec<JobCard>,
    active: Vec<JobCard>,
    /// Where the ships of a job are, by its id.
    spots: BTreeMap<u64, (String, Pose)>,
    /// What a new player has still to choose from, by key.
    starts: Vec<String>,
    /// When the time left on the cards was told.
    told: Option<Instant>,
    /// When the clock of a race began, by its job's id.
    races: BTreeMap<u64, Instant>,
}

#[derive(Deserialize)]
struct Named {
    id: String,
    name: String,
}

impl Jobs {
    pub fn load(data: &Path) -> Result<Self, String> {
        let content = Content::load(data).map_err(|e| e.to_string())?;
        let mut names = BTreeMap::new();
        for id in &content.people {
            let path = data.join("characters").join(format!("{id}.ron"));
            let text = std::fs::read_to_string(&path).map_err(|e| format!("{}: {e}", path.display()))?;
            let who: Named = ron::from_str(&text).map_err(|e| format!("{}: {e}", path.display()))?;
            names.insert(who.id, who.name);
        }
        Ok(Self { content, names, ..Self::default() })
    }

    /// How long the sides of a crate of something are, metres. The same as the server says.
    pub fn crate_edge(&self, good: &str) -> f64 {
        self.content.crate_edge(good)
    }

    /// Forget the last server's jobs.
    pub fn clear(&mut self) {
        self.offers.clear();
        self.active.clear();
        self.spots.clear();
        self.starts.clear();
        self.races.clear();
    }

    pub fn hear(&mut self, e: &GameEvent) {
        // Told again within a second if they still matter.
        if let GameEvent::JobChanged { job, .. } = e {
            self.spots.remove(job);
        }
        match e {
            GameEvent::Jobs { offers, active, .. } => {
                self.offers.clone_from(offers);
                self.active.clone_from(active);
                self.told = Some(Instant::now());
                self.races.retain(|id, _| active.iter().any(|c| c.id == *id));
            }
            GameEvent::Begin { starts } => self.starts.clone_from(starts),
            GameEvent::JobSpot { job, name, pose } => drop(self.spots.insert(*job, (name.clone(), *pose))),
            GameEvent::JobChanged { job, done: true, .. } => self.active.retain(|c| c.id != *job),
            GameEvent::JobChanged { job, stage, .. } => {
                for c in self.active.iter_mut().filter(|c| c.id == *job) {
                    (c.stage, c.done) = (*stage, 0);
                }
            }
            GameEvent::JobCount { job, stage, done } => {
                // The first gate starts the clock.
                let timed = |c: &&JobCard| c.id == *job && self.content.def(&c.key).is_some_and(|d| d.score.is_some());
                if *done == 1 && self.active.iter().any(|c| timed(&c)) {
                    self.races.entry(*job).or_insert_with(Instant::now);
                }
                for c in self.active.iter_mut().filter(|c| c.id == *job) {
                    (c.stage, c.done) = (*stage, *done);
                }
            }
            _ => {}
        }
    }

    /// A guide line as the event the interface speaks aloud and shows as a subtitle.
    pub fn speech(&self, line: &str) -> Option<Value> {
        let l = self.content.lines.get(line)?;
        let who = self.names.get(&l.who).unwrap_or(&l.who);
        Some(json!({ "type": "Speech", "who": who, "text": l.text, "line": l.id }))
    }

    /// The `offers`, `jobs` and `objective` keys of the interface's state.
    pub fn show(&self, into: &mut Value) {
        let known = |c: &JobCard| Some((c.clone(), self.content.def(&c.key)?));
        let offers: Vec<_> = self.offers.iter().filter_map(known).map(|(c, d)| self.offer(&c, d)).collect();
        let jobs: Vec<_> = self.active.iter().filter_map(known).map(|(c, d)| self.job(&c, d)).collect();
        // Not on the card: it changes every second, and whoever shows cards would draw them anew each time.
        let time = self.active.iter().find_map(|c| Some(self.time(c, self.content.def(&c.key)?))).unwrap_or_default();
        into["objective"] = jobs.first().map_or_else(|| json!({}), |j| {
            let known = j["notes"].as_array().into_iter().flatten().map(|n| json!({ "text": n, "done": true }));
            let steps: Vec<_> = known.chain([json!({ "text": j["now"], "done": false })]).collect();
            json!({ "title": j["title"], "steps": steps, "time": time })
        });
        into["offers"] = offers.into();
        into["jobs"] = jobs.into();
        into["begin"] = self.starts.iter().filter_map(|key| self.start(key)).collect();
    }

    /// The points of the step in hand, from the next one on, and how many it had.
    pub fn marks(&self) -> Option<(Vec<&Mark>, u32, u32)> {
        let to_do = |c: &JobCard| {
            let all = self.content.marks.get(&c.key)?;
            let (_, n, of) = next(all, c.stage, c.done)?;
            Some((all.iter().filter(|m| m.step == c.stage).skip(n as usize).collect(), n, of))
        };
        self.active.iter().find_map(to_do)
    }

    /// What is special about the job in hand that is shown, and the step it is at.
    pub fn twist(&self) -> Option<(&Twist, u8)> {
        self.active.iter().find_map(|c| Some((self.content.twists.get(&c.key)?, c.stage)))
    }

    /// Everything the crew can pick between now, each with its name.
    pub fn choices(&self) -> Vec<(&str, Mark)> {
        let Some((t, stage)) = self.twist() else { return Vec::new() };
        let of = t.choices.iter().filter(|c| c.step == stage);
        of.flat_map(|c| c.options.iter().enumerate().filter_map(|(i, o)| Some((o.name.as_str(), c.mark(i)?)))).collect()
    }

    /// The people of a case under way, always there to see, and whether it is time to name one.
    pub fn suspects(&self) -> Option<(Vec<(&str, Mark)>, bool)> {
        let case = |c: &JobCard| {
            let case = self.content.cases.get(&c.key)?;
            Some((case.suspects.iter().map(|s| s.name.as_str()).zip(case.people(c.stage, 0.0)).collect(), c.stage == 2))
        };
        self.active.iter().find_map(case)
    }

    /// The port where the step in hand has to be done, if it can only be done there.
    pub fn done_at(&self) -> Option<&str> {
        let c = self.active.first()?;
        let d = self.content.def(&c.key)?;
        let station = |site: &str| self.content.sites.get(site).map(|s| s.station.as_str());
        match &d.steps.get(usize::from(c.stage))?.goal {
            Goal::Clearance(port) | Goal::Leave(port) => Some(port),
            Goal::Enter(site) => station(site),
            Goal::Load => station(&d.from),
            Goal::Do(Verb::Buy, ..) => station(&d.from),
            Goal::Do(..) if self.spots.contains_key(&c.id) => None,
            Goal::Do(..) => self.point_at(c).filter(|port| !port.is_empty()),
            _ => None,
        }
    }

    fn tool(&self, c: &JobCard, d: &JobDef) -> Option<ToolHead> {
        let all = self.content.marks.get(&c.key).map_or(&[][..], Vec::as_slice);
        let choice = || self.content.twists.get(&c.key)?.choices.iter().find(|o| o.step == c.stage).map(|o| o.by);
        let naming = || self.content.cases.get(&c.key)?.people(c.stage, 0.0).next().filter(|_| c.stage == 2).map(|m| m.by);
        match next(all, c.stage, c.done).map(|n| n.0.by).or_else(choice).or_else(naming) {
            Some(By::Tool(head)) => Some(head),
            Some(_) => None,
            // A seam is tested cold, and warmed before it is cracked.
            None => match &d.steps.get(usize::from(c.stage))?.goal {
                g @ Goal::Do(verb, ..) if goal(g) == "Seam" => Some(if *verb == Verb::Sample { ToolHead::Drill } else { ToolHead::Cutter }),
                _ => None,
            },
        }
    }

    /// The port or outpost where the points or choices of the step in hand are.
    fn point_at(&self, c: &JobCard) -> Option<&str> {
        let all = self.content.marks.get(&c.key).map_or(&[][..], Vec::as_slice);
        let point = next(all, c.stage, c.done).map(|n| n.0.near);
        let choice = || self.content.twists.get(&c.key)?.choices.iter().find(|o| o.step == c.stage).map(|o| o.near);
        point.or_else(choice).map(|n| n.station())
    }

    /// The job in hand starts or goes on at another port: says to fly there, and what to do then.
    pub fn first_fly_to(name: &str, v: &mut Value) {
        let now = v["jobs"][0]["now"].as_str().unwrap_or_default().to_owned();
        let fly = format!("Fly to {name}");
        v["jobs"][0]["hint"] = format!("The next step is there: {now}.").into();
        v["jobs"][0]["now"] = fly.as_str().into();
        if let Some(step) = v["objective"]["steps"].as_array_mut().and_then(|s| s.last_mut()) {
            step["text"] = fly.into();
        }
    }

    /// Standing at a port that the job in hand has only to pass or has left, after a tow for instance: says to leave it.
    pub fn first_leave(&self, port: &str, v: &mut Value) {
        if !matches!(v["jobs"][0]["goal"].as_str(), Some("Burn" | "Air" | "Land")) {
            return;
        }
        let leave = format!("Leave {port}");
        v["jobs"][0]["goal"] = "Leave".into();
        v["jobs"][0]["hint"] = "Call the tower, then lift off.".into();
        v["jobs"][0]["now"] = leave.as_str().into();
        if let Some(step) = v["objective"]["steps"].as_array_mut().and_then(|s| s.last_mut()) {
            step["text"] = leave.into();
        }
    }

    /// The key of the port that the first job in hand goes to next.
    pub fn bound_for(&self) -> Option<&str> {
        let c = self.active.first()?;
        let d = self.content.def(&c.key)?;
        let station = |site: &str| self.content.sites.get(site).map(|s| s.station.as_str());
        // A ship to find, follow or stop is where to go.
        if self.spots.contains_key(&c.id) {
            return None;
        }
        match &d.steps.get(usize::from(c.stage))?.goal {
            Goal::Enter(site) => station(site),
            Goal::Land(port) => Some(port),
            Goal::Load | Goal::Do(Verb::Buy, ..) => station(&d.from),
            // Its points lead the way, if it has any.
            Goal::Do(..) if self.point_at(c).is_some() => None,
            _ => station(&d.to),
        }
    }

    /// Until its crates are loaded, the port they are for.
    pub fn loading_for(&self) -> Option<&str> {
        let c = self.active.first()?;
        let d = self.content.def(&c.key)?;
        let loading = d.steps.iter().skip(c.stage.into()).any(|s| matches!(s.goal, Goal::Load));
        self.content.sites.get(&d.to).filter(|_| loading).map(|s| s.station.as_str())
    }

    /// The ships to go to.
    pub fn spots(&self) -> impl Iterator<Item = &(String, Pose)> {
        self.spots.iter().filter(|(id, _)| self.active.iter().any(|c| c.id == **id)).map(|(_, s)| s)
    }

    /// Every job behind the switch, by kind, for the test menu.
    pub fn for_tests(&self) -> Vec<Value> {
        let mut all: Vec<_> = self.content.jobs.iter().filter(|(_, d)| d.trial).collect();
        all.sort_by_key(|(key, d)| (format!("{:?}", d.work), d.grade, *key));
        let station = |d: &JobDef| self.content.sites.get(&d.from).map(|s| s.station.clone());
        let seated = |d: &JobDef| matches!(d.steps.first().map(|s| &s.goal), Some(Goal::Clearance(_) | Goal::Leave(_)));
        all.into_iter()
            .map(|(key, d)| json!({ "key": key, "title": d.title, "line": line(d), "about": d.summary, "station": station(d), "seated": seated(d), "fights": self.content.fights.contains_key(key) }))
            .collect()
    }

    /// What the screen shows of one way to begin.
    fn start(&self, key: &str) -> Option<Value> {
        let s = self.content.starts.iter().find(|s| s.key == key)?;
        let (job, spec, cabin) = (self.content.jobs.get(&s.job)?, ship_spec(&s.ship)?, cabin(&s.ship)?);
        Some(json!({
            "key": s.key,
            "title": s.title,
            "about": s.about,
            "ship": spec.name,
            "maker": spec.maker,
            "length": spec.size.x,
            "places": cabin.crates.len(),
            "seats": cabin.seats.len(),
            "ship_about": s.ship_about,
            "job": job.title,
            "job_about": job.summary,
            "pay": job.pay,
        }))
    }

    fn site(&self, key: &str) -> String {
        self.content.sites.get(key).map_or_else(|| key.to_owned(), |s| s.name.clone())
    }

    fn offer(&self, c: &JobCard, d: &JobDef) -> Value {
        json!({
            "id": c.id,
            "title": d.title,
            "line": line(d),
            "group": group(d.work),
            "pay": c.pay,
            "danger": format!("{:?}", d.danger),
            // The server's only note on an offer is why it cannot be taken.
            "can_take": c.notes.is_empty(),
            "why_not": c.notes.first().map_or("", String::as_str),
            "by_player": false,
            "guide": d.once,
            "off_record": d.illegal,
            "about": d.summary,
            "route": [{ "name": self.site(&d.from) }, { "name": self.site(&d.to) }],
            "terms": self.terms(d),
            // What goes wrong and what it costs. Nobody takes a job without having been told.
            "warnings": d.mishaps.iter().map(|m| m.warning.as_str()).collect::<Vec<_>>(),
        })
    }

    fn job(&self, c: &JobCard, d: &JobDef) -> Value {
        let stage = usize::from(c.stage);
        let steps: Vec<_> = d.steps.iter().enumerate().map(|(i, s)| json!({ "text": s.title, "done": i < stage })).collect();
        json!({
            "id": c.id,
            "title": d.title,
            "line": line(d),
            "pay": c.pay,
            "progress": stage as f64 / d.steps.len().max(1) as f64,
            "stage": d.steps.get(stage).map_or("", |s| s.title.as_str()),
            "now": d.steps.get(stage).map_or(String::new(), |s| so_far(&s.title, &s.goal, c.done)),
            "hint": d.steps.get(stage).map_or("", |s| s.hint.as_str()),
            "good": d.good,
            "from": d.from,
            "to": d.to,
            "cargo": self.content.goods.get(&d.good).map_or("", |g| g.name.as_str()),
            "goal": d.steps.get(stage).map_or("", |s| goal(&s.goal)),
            // The head of the hand tool it is done with, however far off it is.
            "tool": self.tool(c, d).map(|t| format!("{t:?}")),
            "site": d.steps.get(stage).map_or("", |s| if let Goal::Enter(site) = &s.goal { site.as_str() } else { "" }),
            "wants": d.steps.get(stage).and_then(|s| if let Goal::Do(verb, what, n) = &s.goal { Some(json!([format!("{verb:?}"), what, n])) } else { None }),
            "steps": steps,
            "deposit": d.deposit,
            "notes": c.notes,
            // The person to stay near. Nobody has the id 0.
            "guard": c.guard.map_or(0, |id| id.0),
        })
    }

    /// The clock of a job in words, or nothing if it has none.
    fn time(&self, c: &JobCard, d: &JobDef) -> String {
        let since = |t: Option<&Instant>| t.map_or(0, |t| t.elapsed().as_secs() as i64);
        if let (Some(began), Some(score)) = (self.races.get(&c.id), &d.score) {
            return race_time(since(Some(began)) as u32, score);
        }
        time_left(c, d, since(self.told.as_ref()))
    }

    fn terms(&self, d: &JobDef) -> Value {
        let mut t = vec![];
        if let Some(client) = self.content.clients.get(&d.client) {
            t.push(["Posted by".to_owned(), client.name.clone()]);
        }
        if d.trust > 0 {
            t.push(["Trust needed".into(), format!("{} of 5", d.trust)]);
        }
        if d.crates > 0 {
            t.push(["Room needed".into(), count(d.crates, "crate")]);
        }
        if d.crew > 1 {
            t.push(["Best with".into(), format!("{} people", d.crew)]);
        }
        if d.deposit > 0 {
            t.push(["Held until done".into(), format!("{} credits", d.deposit)]);
        }
        if let (Some(m), 1..) = (d.due_minutes, d.late_loses) {
            t.push([format!("After {m} min"), format!("Lose {}%", d.late_loses)]);
        }
        if let Some(m) = d.expires_minutes {
            t.push(["Ends unpaid after".into(), format!("{m} min")]);
        }
        if d.damage_loses > 0 {
            t.push(["If every crate is ruined".into(), format!("Lose {}%", d.damage_loses)]);
        }
        json!(t)
    }
}

/// The step's title and, once it has begun, how far along it is: `Crack 3 seams: 1 done`.
fn so_far(title: &str, goal: &Goal, done: u32) -> String {
    match goal {
        Goal::Do(Verb::Buy | Verb::Sell | Verb::Refine, ..) if done > 0 => format!("{title}: {done} kg done"),
        Goal::Do(Verb::Guard, ..) if done > 0 => format!("{title}: {done} min done"),
        Goal::Do(..) if done > 0 => format!("{title}: {done} done"),
        _ => title.to_owned(),
    }
}

/// What the step wants, in one word, for the marker that leads there.
fn goal(g: &Goal) -> &'static str {
    match g {
        Goal::Enter(_) => "Enter",
        Goal::Load => "Load",
        Goal::Sit => "Sit",
        Goal::Clearance(_) => "Clearance",
        Goal::Leave(_) => "Leave",
        Goal::Burn => "Burn",
        Goal::Air(_) => "Air",
        Goal::Land(_) => "Land",
        Goal::Deliver => "Deliver",
        Goal::Do(Verb::Buy | Verb::Sell | Verb::Refine, ..) => "Shop",
        Goal::Do(Verb::Sample | Verb::Crack, what, _) if what == "lampstone" => "Seam",
        Goal::Do(..) => "Do",
    }
}

fn count(n: u8, what: &str) -> String {
    format!("{n} {what}{}", if n == 1 { "" } else { "s" })
}

fn line(d: &JobDef) -> String {
    let mut parts = vec![words(d.work).to_owned()];
    if d.crates > 0 {
        parts.push(count(d.crates, "crate"));
    }
    parts.push(d.due_minutes.map_or("no hurry".into(), |m| format!("due in {m} min")));
    parts.join(", ")
}

fn clock(seconds: i64) -> String {
    format!("{}:{:02}", seconds / 60, seconds % 60)
}

/// `passed` is how long ago the card was sent, seconds.
fn time_left(c: &JobCard, d: &JobDef, passed: i64) -> String {
    match (c.late_in.map(|s| s - passed), c.ends_in.map(|s| s - passed)) {
        (Some(s), _) if s > 0 => format!("{} left", clock(s)),
        (Some(_), Some(s)) => format!("Late: {}% less pay. Over in {}", d.late_loses, clock(s.max(0))),
        (Some(_), None) => format!("Late: {}% less pay", d.late_loses),
        (None, Some(s)) => format!("{} left, then no pay", clock(s.max(0))),
        (None, None) => String::new(),
    }
}

fn race_time(seconds: u32, score: &tl_jobs::Score) -> String {
    let now = clock(seconds.into());
    match score.tiers.iter().find(|t| seconds <= t.0) {
        Some((limit, 100)) => format!("{now}. Full pay until {}", clock((*limit).into())),
        Some((limit, percent)) => format!("{now}. {percent}% of the pay until {}", clock((*limit).into())),
        None => format!("{now}. {}% of the pay", score.otherwise),
    }
}

fn words(w: Work) -> &'static str {
    match w {
        Work::Racing => "Racing",
        Work::Hauling => "Hauling",
        Work::Courier => "Courier",
        Work::Trading => "Trading",
        Work::Surveying => "Surveying",
        Work::FuelSkimming => "Fuel skimming",
        Work::Smuggling => "Smuggling",
        Work::Mining => "Mining",
        Work::Salvage => "Salvage",
        Work::Repair => "Repair",
        Work::BountyHunting => "Bounty",
        Work::Escort => "Escort",
        Work::Piracy => "Piracy",
        Work::HiredSoldier => "Hired soldier",
        Work::Passengers => "Passengers",
        Work::MedicalRescue => "Medical rescue",
        Work::Investigation => "Investigation",
    }
}

/// The job board's headings.
fn group(w: Work) -> &'static str {
    match w {
        Work::Racing | Work::FuelSkimming => "Fly and land",
        Work::Hauling | Work::Courier | Work::Trading | Work::Smuggling => "Carry things",
        Work::Mining | Work::Salvage | Work::Repair => "Cut and fix",
        // All of these on offer are fought from a ship.
        Work::Escort | Work::Piracy | Work::BountyHunting | Work::HiredSoldier => "Ship guns",
        Work::Surveying | Work::Investigation => "Scan and hide",
        Work::Passengers | Work::MedicalRescue => "Look after people",
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn card(id: u64, key: &str, stage: u8) -> JobCard {
        JobCard { id, key: key.into(), stage, done: 0, pay: 2400, late_in: None, ends_in: None, crates: vec![], notes: vec![], guard: None }
    }

    #[test]
    fn the_first_delivery_reads_well_and_moves_on() {
        let mut jobs = Jobs::load(Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data"))).unwrap();
        let key = "first_delivery";
        jobs.hear(&GameEvent::Jobs { offers: vec![card(1, key, 0)], active: vec![card(2, key, 0)], balance: 0 });
        jobs.hear(&GameEvent::JobChanged { job: 2, stage: 1, done: false });
        let mut v = json!({});
        jobs.show(&mut v);
        assert_eq!(v["offers"][0]["line"], "Hauling, 1 crate, no hurry");
        assert_eq!(v["offers"][0]["terms"][0], json!(["Posted by", "Vantry Clinic"]));
        assert_eq!(v["objective"]["steps"][0]["text"], "Load the medicine");
        assert_eq!(v["jobs"][0]["steps"][0]["done"], true);
        assert_eq!((&v["offers"][0]["guide"], &v["jobs"][0]["goal"]), (&json!(true), &json!("Load")));
        let (mut to, mut loading) = (vec![], vec![]);
        for stage in 0..9 {
            jobs.hear(&GameEvent::JobChanged { job: 2, stage, done: false });
            to.push(jobs.bound_for().unwrap().to_owned());
            loading.extend(jobs.loading_for().map(|port| (stage, port.to_owned())));
        }
        assert_eq!(loading, [(0, "vantry".to_owned()), (1, "vantry".to_owned())], "a job whose crates are still on the floor goes where they go");
        assert_eq!(to, [["corrin"; 2].as_slice(), &["vantry"; 7]].concat());
        let pose = Pose { frame: tl_core::FrameId::System, pos: glam::DVec3::ZERO, rot: glam::DQuat::IDENTITY };
        jobs.hear(&GameEvent::JobSpot { job: 2, name: "Early Lunch".into(), pose });
        assert_eq!(jobs.bound_for(), None, "the ship to go to, and not the port after it");

        jobs.hear(&GameEvent::JobChanged { job: 2, stage: 9, done: true });
        jobs.show(&mut v);
        assert_eq!((&v["jobs"], &v["objective"]), (&json!([]), &json!({})));
    }

    #[test]
    fn a_job_says_what_a_mistake_costs_before_it_is_taken() {
        let mut jobs = Jobs::load(Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data"))).unwrap();
        let all: Vec<(String, JobDef)> = jobs.content.jobs.iter().map(|(k, d)| (k.clone(), d.clone())).collect();
        jobs.hear(&GameEvent::Jobs { offers: all.iter().zip(1..).map(|((k, _), id)| card(id, k, 0)).collect(), active: vec![], balance: 0 });
        let mut v = json!({});
        jobs.show(&mut v);
        let shown: BTreeMap<_, _> = v["offers"].as_array().unwrap().iter().map(|o| (o["id"].as_u64().unwrap(), o)).collect();
        for ((key, d), id) in all.iter().zip(1..) {
            let o = shown[&id];
            assert_eq!(o["warnings"], json!(d.mishaps.iter().map(|m| &m.warning).collect::<Vec<_>>()), "{key}");
            assert_eq!(o["terms"].as_array().unwrap().iter().any(|t| t[0] == "Trust needed"), d.trust > 0, "{key}");
        }
        assert!(all.iter().any(|(_, d)| !d.mishaps.is_empty() && d.trust > 0));
    }

    /// Boards offer the work of both ports, so a job can be taken 100 million metres from its first step.
    #[test]
    fn a_job_taken_at_the_other_port_says_to_fly_there_first() {
        let mut jobs = Jobs::load(Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data"))).unwrap();
        for key in jobs.content.jobs.iter().filter(|(k, d)| d.trial && !jobs.content.fights.contains_key(*k)).map(|(k, _)| k.clone()).collect::<Vec<_>>() {
            jobs.hear(&GameEvent::Jobs { offers: vec![], active: vec![card(2, &key, 0)], balance: 0 });
            let from = &jobs.content.sites[&jobs.content.def(&key).unwrap().from].station;
            let mined = key.starts_with("mining");
            assert_eq!(jobs.done_at(), (!mined).then_some(from.as_str()), "{key}");
            assert_eq!(mined.then(|| jobs.bound_for().unwrap()), mined.then_some("vantry"), "{key}");
        }
        jobs.hear(&GameEvent::Jobs { offers: vec![], active: vec![card(2, "surveying_dark_lamps", 0)], balance: 0 });
        let mut v = json!({});
        jobs.show(&mut v);
        Jobs::first_fly_to("Vantry", &mut v);
        assert_eq!(v["objective"]["steps"][0]["text"], "Fly to Vantry");
        assert_eq!((&v["jobs"][0]["now"], &v["jobs"][0]["hint"]), (&json!("Fly to Vantry"), &json!("The next step is there: Scan 5 lamp bases.")));
    }

    /// With tea to buy on the Ring, the marker led from the job board to the pilot's seat, for the port where it is sold.
    /// A new player asked where the drill was: the step only said to take it out. What the hint names has to be
    /// what the game offers, or the words under it about the button are wrong or missing.
    #[test]
    fn a_step_that_names_a_tool_is_done_with_it() {
        let jobs = Jobs::load(Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data"))).unwrap();
        let names = [("drill", ToolHead::Drill), ("cutter", ToolHead::Cutter), ("scanner", ToolHead::Scan), ("sealer", ToolHead::Patch), ("medical head", ToolHead::Med)];
        let (mut seen, mut wrong) = (0, Vec::new());
        for (key, d) in &jobs.content.jobs {
            if !d.trial {
                continue;
            }
            for (stage, step) in d.steps.iter().enumerate() {
                let head = jobs.tool(&card(1, key, stage as u8), d);
                let said: Vec<_> = names.iter().filter(|(n, _)| ["hold the ", "hold your ", "take out the ", "change to the "].iter().any(|v| step.hint.to_lowercase().contains(&format!("{v}{n}")))).map(|(_, t)| *t).collect();
                seen += usize::from(!said.is_empty());
                if !said.is_empty() && !head.is_some_and(|h| said.contains(&h)) {
                    wrong.push(format!("{key}, {}: {} ({head:?})", step.title, step.hint));
                }
            }
        }
        assert!(seen > 5 && wrong.is_empty(), "{seen} {wrong:#?}");
        let first = |key: &str, stage| jobs.tool(&card(1, key, stage), &jobs.content.jobs[key]);
        assert_eq!([first("first_dig", 7), first("first_dig", 8), first("first_dig", 9)], [Some(ToolHead::Drill), Some(ToolHead::Cutter), None]);
        assert_eq!([first("first_repair", 7), first("first_survey", 7)], [Some(ToolHead::Patch), Some(ToolHead::Scan)]);
    }

    #[test]
    fn nothing_leads_away_from_the_port_where_a_step_is_done() {
        let mut jobs = Jobs::load(Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data"))).unwrap();
        let (mut wrong, mut bought) = (vec![], 0);
        for (key, steps) in jobs.content.jobs.iter().map(|(k, d)| (k.clone(), d.steps.clone())).collect::<Vec<_>>() {
            jobs.hear(&GameEvent::Jobs { offers: vec![], active: vec![card(2, &key, 0)], balance: 0 });
            for (stage, step) in steps.iter().enumerate().filter(|(_, s)| matches!(s.goal, Goal::Load | Goal::Do(..))) { // whoever leaves is led onward
                jobs.hear(&GameEvent::JobChanged { job: 2, stage: stage as u8, done: false });
                bought += u32::from(matches!(step.goal, Goal::Do(Verb::Buy, ..)));
                match (jobs.done_at(), jobs.bound_for()) {
                    (Some(here), Some(there)) if here != there => wrong.push(format!("{key}, \"{}\": done at {here}, and the marker leads to {there}", step.title)),
                    _ => {}
                }
            }
        }
        assert!(wrong.is_empty(), "{}", wrong.join("\n"));
        assert!(bought > 3);
    }

    /// Jobs had a deadline that nobody could see.
    #[test]
    fn the_time_left_is_shown() {
        let jobs = Jobs::load(Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data"))).unwrap();
        let tea = jobs.content.def("canteen_tea").unwrap();
        let mut c = card(2, "canteen_tea", 0);
        assert_eq!(time_left(&c, tea, 5), "");
        (c.late_in, c.ends_in) = (Some(75), Some(200));
        assert_eq!([0, 70, 75, 300].map(|s| time_left(&c, tea, s)), ["1:15 left", "0:05 left", "Late: 30% less pay. Over in 2:05", "Late: 30% less pay. Over in 0:00"]);
        c.late_in = None;
        assert_eq!(time_left(&c, tea, 20), "3:00 left, then no pay");
        let race = jobs.content.def("racing_round_the_ring").unwrap().score.as_ref().unwrap();
        assert_eq!([9, 100, 999].map(|s| race_time(s, race)), ["0:09. Full pay until 1:20", "1:40. 85% of the pay until 1:45", "16:39. 50% of the pay"]);
    }

    #[test]
    fn a_tow_to_another_port_says_to_leave_it_first() {
        let mut jobs = Jobs::load(Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data"))).unwrap();
        let steps = jobs.content.def("canteen_tea").unwrap().steps.clone();
        for (i, s) in steps.iter().enumerate() {
            jobs.hear(&GameEvent::Jobs { offers: vec![], active: vec![card(2, "canteen_tea", i as u8)], balance: 0 });
            let mut v = json!({});
            jobs.show(&mut v);
            let was = v["jobs"][0].clone();
            jobs.first_leave("Hale Yard", &mut v);
            if matches!(s.goal, Goal::Burn | Goal::Air(_) | Goal::Land(_)) {
                assert_eq!((&v["jobs"][0]["goal"], &v["objective"]["steps"][0]["text"]), (&json!("Leave"), &json!("Leave Hale Yard")));
            } else {
                assert_eq!(v["jobs"][0], was);
            }
        }
    }

    #[test]
    fn a_case_shows_who_was_near_and_what_is_known() {
        let mut jobs = Jobs::load(Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data"))).unwrap();
        let mut c = card(2, "investigation_the_missing_lamps", 1);
        c.notes = vec!["Boot prints in the dust: small boots.".into()];
        jobs.hear(&GameEvent::Jobs { offers: vec![], active: vec![c], balance: 0 });
        let mut v = json!({});
        jobs.show(&mut v);
        let steps = &v["objective"]["steps"];
        assert_eq!((&steps[0]["text"], &steps[1]["text"]), (&json!("Boot prints in the dust: small boots."), &json!("Question 4 people")));
        // Asked one after another, in the order they are listed.
        let (people, naming) = jobs.suspects().unwrap();
        let asked: Vec<_> = jobs.marks().unwrap().0.iter().map(|m| m.at).collect();
        assert_eq!((asked, naming), (people.iter().map(|p| p.1.at).collect(), false));
        jobs.hear(&GameEvent::JobChanged { job: 2, stage: 2, done: false });
        assert!(jobs.suspects().unwrap().1 && jobs.marks().is_none());
    }

    #[test]
    fn every_step_of_the_first_delivery_can_be_spoken() {
        let jobs = Jobs::load(Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data"))).unwrap();
        for step in &jobs.content.def("first_delivery").unwrap().steps {
            let said = jobs.speech(step.say.as_ref().unwrap()).unwrap();
            assert!(said["who"].as_str().unwrap().contains(char::is_uppercase), "{said}");
        }
    }
}
