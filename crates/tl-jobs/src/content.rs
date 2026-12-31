use serde::{de::DeserializeOwned, Deserialize, Serialize};
use std::{
    collections::BTreeMap,
    fmt, fs,
    path::{Path, PathBuf},
};
use tl_core::msg::TowerLine;

/// Everything in `data/` that jobs need. Load it once with [`Content::load`].
#[derive(Clone, Debug, Default)]
pub struct Content {
    pub goods: BTreeMap<String, Good>,
    pub sites: BTreeMap<String, Site>,
    pub clients: BTreeMap<String, Client>,
    /// Key is the file name in `data/jobs/board`.
    pub jobs: BTreeMap<String, JobDef>,
    pub new_player: NewPlayer,
    /// Spoken lines by id, which also serve as subtitles.
    pub lines: BTreeMap<String, Line>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Good {
    pub name: String,
    pub crate_mass_kg: f64,
    /// Outside edge of the crate, metres.
    pub crate_edge_m: f64,
    /// What a full crate is worth, in credits.
    pub value: i64,
    /// Knocks slower than this do no harm, metres a second.
    pub safe_knock: f64,
    /// One knock this fast ruins the crate.
    pub ruin_knock: f64,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Site {
    pub name: String,
    /// Key of the port it belongs to, such as `vantry`.
    pub station: String,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Client {
    pub name: String,
    /// What it starts with when a server is first set up.
    pub credits: i64,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NewPlayer {
    pub ship: String,
    pub site: String,
    pub credits: i64,
    /// Taken for landing without clearance.
    pub landing_fine: i64,
    /// Who fines are paid to.
    pub port: String,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub enum Danger {
    None,
    Low,
    Medium,
    High,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct JobDef {
    pub title: String,
    pub summary: String,
    pub client: String,
    pub danger: Danger,
    pub good: String,
    pub crates: u8,
    /// Sites where the crates wait and where they are wanted.
    pub from: String,
    pub to: String,
    pub pay: i64,
    /// Held from the leader until the work is done, and lost if it is not.
    #[serde(default)]
    pub deposit: i64,
    /// Finishing later than this costs `late_loses` percent of the pay.
    #[serde(default)]
    pub due_minutes: Option<u32>,
    #[serde(default)]
    pub late_loses: u8,
    /// Percent of the pay lost if every crate arrives ruined.
    pub damage_loses: u8,
    /// The contract ends unpaid after this long.
    #[serde(default)]
    pub expires_minutes: Option<u32>,
    /// Can be finished only once by each player.
    #[serde(default)]
    pub once: bool,
    /// Another job that must be finished first.
    #[serde(default)]
    pub after: Option<String>,
    /// Paid with new money instead of the client's own. Only for `once` jobs, so it cannot be farmed.
    #[serde(default)]
    pub paid_by_mint: bool,
    pub steps: Vec<Step>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Step {
    pub goal: Goal,
    pub title: String,
    pub hint: String,
    /// Key of a spoken line, played when the step begins.
    #[serde(default)]
    pub say: Option<String>,
}

/// What finishes a step. From `Load` on, only a ship carrying all the crates counts.
#[derive(Clone, Debug, PartialEq, Eq, Deserialize)]
pub enum Goal {
    Enter(String),
    Load,
    Sit,
    Clearance(String),
    Leave(String),
    Burn,
    Air(String),
    Land(String),
    /// Always the last step.
    Deliver,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Line {
    /// Unique across the game. Also names the voice file.
    pub id: String,
    /// A file name in `data/characters`.
    pub who: String,
    /// One spoken breath, at most 200 characters. Tower lines may hold `{pad}` or `{place}`.
    pub text: String,
}

#[derive(Debug)]
pub struct ContentError(pub String);
impl fmt::Display for ContentError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}
impl std::error::Error for ContentError {}

fn read<T: DeserializeOwned>(path: &Path) -> Result<T, ContentError> {
    let err = |e: &dyn fmt::Display| ContentError(format!("{}: {e}", path.display()));
    let text = fs::read_to_string(path).map_err(|e| err(&e))?;
    ron::Options::default().with_default_extension(ron::extensions::Extensions::IMPLICIT_SOME).from_str(&text).map_err(|e| err(&e))
}

fn ron_files(dir: &Path) -> Result<Vec<PathBuf>, ContentError> {
    let list = fs::read_dir(dir).map_err(|e| ContentError(format!("{}: {e}", dir.display())))?;
    let mut files: Vec<_> = list.filter_map(|f| f.ok().map(|f| f.path())).filter(|p| p.extension().is_some_and(|e| e == "ron")).collect();
    files.sort();
    Ok(files)
}

fn read_all<T: DeserializeOwned>(dir: &Path) -> Result<BTreeMap<String, T>, ContentError> {
    let mut all = BTreeMap::new();
    for file in ron_files(dir)? {
        for (key, value) in read::<BTreeMap<String, T>>(&file)? {
            if all.insert(key.clone(), value).is_some() {
                return Err(ContentError(format!("{}: {key} is defined twice", file.display())));
            }
        }
    }
    Ok(all)
}

fn read_lines(dir: &Path) -> Result<BTreeMap<String, Line>, ContentError> {
    let mut all = BTreeMap::new();
    for file in ron_files(dir)? {
        for line in read::<Vec<Line>>(&file)? {
            let bad = |why: &str| ContentError(format!("{}: {} {why}", file.display(), line.id));
            if line.text.is_empty() || line.text.chars().count() > 200 {
                return Err(bad("must have 1 to 200 characters"));
            }
            if all.contains_key(&line.id) {
                return Err(bad("is used twice"));
            }
            all.insert(line.id.clone(), line);
        }
    }
    Ok(all)
}

impl Content {
    /// `data` is the repository's `data` folder.
    pub fn load(data: &Path) -> Result<Self, ContentError> {
        let jobs_dir = data.join("jobs");
        let mut jobs = BTreeMap::new();
        for file in ron_files(&jobs_dir.join("board"))? {
            let key = file.file_stem().unwrap_or_default().to_string_lossy().into_owned();
            jobs.insert(key, read(&file)?);
        }
        let c = Self {
            goods: read_all(&data.join("goods"))?,
            sites: read(&jobs_dir.join("sites.ron"))?,
            clients: read(&jobs_dir.join("clients.ron"))?,
            new_player: read(&jobs_dir.join("new_player.ron"))?,
            lines: read_lines(&data.join("dialogue"))?,
            jobs,
        };
        c.check().map_err(ContentError)?;
        Ok(c)
    }

    /// Every name must lead somewhere and every number must make sense.
    pub fn check(&self) -> Result<(), String> {
        let ports: Vec<&str> = self.sites.values().map(|s| s.station.as_str()).collect();
        for (key, g) in &self.goods {
            let sizes = g.crate_mass_kg > 0.0 && g.crate_edge_m > 0.0 && g.value >= 0;
            if !sizes || g.safe_knock < 0.0 || g.ruin_knock.partial_cmp(&g.safe_knock) != Some(std::cmp::Ordering::Greater) {
                return Err(format!("good {key}: impossible numbers"));
            }
        }
        for (key, c) in &self.clients {
            if c.credits < 0 {
                return Err(format!("client {key}: negative credits"));
            }
        }
        let n = &self.new_player;
        if !self.sites.contains_key(&n.site) || !self.clients.contains_key(&n.port) || n.credits < 0 || n.landing_fine < 0 {
            return Err("new_player: unknown site or port, or a negative amount".into());
        }
        for (key, j) in &self.jobs {
            let bad = |why: &str| Err(format!("job {key}: {why}"));
            if !self.clients.contains_key(&j.client) || !self.goods.contains_key(&j.good) {
                return bad("unknown client or good");
            }
            if !self.sites.contains_key(&j.from) || !self.sites.contains_key(&j.to) || j.from == j.to {
                return bad("unknown or equal sites");
            }
            if j.after.as_ref().is_some_and(|a| a == key || !self.jobs.contains_key(a)) {
                return bad("`after` names no other job");
            }
            if j.crates == 0 || j.pay <= 0 || j.deposit < 0 || j.late_loses > 100 || j.damage_loses > 100 {
                return bad("impossible numbers");
            }
            if j.paid_by_mint && !j.once {
                return bad("only a `once` job may be paid with new money");
            }
            if j.late_loses > 0 && j.due_minutes.is_none() {
                return bad("`late_loses` needs `due_minutes`");
            }
            if j.steps.iter().filter(|s| s.goal == Goal::Load).count() != 1 || j.steps.iter().filter(|s| s.goal == Goal::Deliver).count() != 1 {
                return bad("needs exactly one Load and one Deliver step");
            }
            if j.steps.last().map(|s| &s.goal) != Some(&Goal::Deliver) || j.steps.len() > 100 {
                return bad("Deliver must be the last step");
            }
            for s in &j.steps {
                let known = match &s.goal {
                    Goal::Enter(site) => self.sites.contains_key(site),
                    Goal::Clearance(p) | Goal::Leave(p) | Goal::Land(p) => ports.contains(&p.as_str()),
                    _ => true,
                };
                if !known || s.say.as_ref().is_some_and(|l| !self.lines.contains_key(l)) {
                    return bad(&format!("step {:?} names an unknown place or line", s.title));
                }
            }
        }
        for port in ports {
            for what in ["cleared", "queue", "too_fast", "landed", "fined"] {
                let id = format!("tower_{port}_{what}");
                if !self.lines.contains_key(&id) {
                    return Err(format!("missing line {id}"));
                }
            }
        }
        Ok(())
    }

    /// The line this port's tower speaks, and its finished words. `None` for an unknown port.
    pub fn tower_words(&self, station: &str, line: &TowerLine) -> Option<(&Line, String)> {
        let (what, mark, number) = match line {
            TowerLine::Cleared { pad } => ("cleared", "{pad}", *pad),
            TowerLine::Queue { place } => ("queue", "{place}", *place),
            TowerLine::TooFast => ("too_fast", "{}", 0),
            TowerLine::Landed => ("landed", "{}", 0),
        };
        let line = self.lines.get(&format!("tower_{station}_{what}"))?;
        Some((line, line.text.replace(mark, &number.to_string())))
    }
}
