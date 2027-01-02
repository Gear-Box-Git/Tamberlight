use serde::{de::DeserializeOwned, Deserialize, Serialize};
use std::{
    collections::{BTreeMap, BTreeSet},
    fmt, fs,
    path::{Path, PathBuf},
};
use tl_core::msg::TowerLine;

/// Everything in `data/` that jobs need. Load it once with [`Content::load`].
#[derive(Clone, Debug, Default)]
pub struct Content {
    pub goods: BTreeMap<String, Good>,
    pub sites: BTreeMap<String, Site>,
    /// Where some of the sites are inside the built places.
    pub spots: BTreeMap<String, Spot>,
    pub clients: BTreeMap<String, Client>,
    /// From `data/jobs/board`, where the key is the file name, and `data/jobs/work`, where each file
    /// maps keys to jobs.
    pub jobs: BTreeMap<String, JobDef>,
    /// What players can ask each other for, by key such as `contract_escort`.
    pub contracts: BTreeMap<String, JobDef>,
    /// Work that is on offer only while an event is on, made from `data/events/jobs.ron`.
    pub rush: BTreeMap<String, JobDef>,
    /// Ports that events can be at.
    pub ports: Vec<crate::rush::Port>,
    /// Points to visit, by the job's key.
    pub marks: BTreeMap<String, Vec<crate::marks::Mark>>,
    pub cases: BTreeMap<String, crate::cases::Case>,
    pub fights: BTreeMap<String, crate::fights::Fight>,
    /// Choices, care and eyes, by the job's key. Their points are in `marks` with the others.
    pub twists: BTreeMap<String, crate::twists::Twist>,
    /// Ids of the people in `data/characters`, who may be named as targets.
    pub people: BTreeSet<String>,
    pub new_player: NewPlayer,
    /// What a new player can begin as, in the order they are shown.
    pub starts: Vec<BeginAs>,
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
    /// For freight: the good that shops know it by. Everything else is its own.
    #[serde(default)]
    pub of: Option<String>,
    /// False for freight, which only dock hands can shift.
    #[serde(default = "yes")]
    pub by_hand: bool,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Site {
    pub name: String,
    /// Key of the port it belongs to, such as `vantry`.
    pub station: String,
}

/// Explained in `data/jobs/spots.ron`.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Spot {
    pub place: String,
    pub area: Vec<Area>,
    #[serde(default)]
    pub drop: Option<Area>,
    pub crates: (f64, f64, f64),
    /// The same site in other places, such as hangars of other sizes.
    #[serde(default)]
    pub also: Vec<Spot>,
}

impl Spot {
    /// Every place the site is in.
    pub fn all(&self) -> impl Iterator<Item = &Spot> {
        std::iter::once(self).chain(&self.also)
    }
}

#[derive(Clone, Debug, PartialEq, Deserialize)]
pub enum Area {
    /// Named in the place's own file.
    Volume(String),
    /// The middle, and half the size.
    Box((f64, f64, f64), (f64, f64, f64)),
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Client {
    pub name: String,
    /// What it starts with when a server is first set up, and the most it is topped up to.
    pub credits: i64,
    /// New money it gets each day until it has `credits` again: what it earns from people the game does
    /// not simulate. This caps how much new money its jobs can bring into the world.
    #[serde(default)]
    pub daily: i64,
    /// Who speaks for it: a file name in `data/characters`.
    #[serde(default)]
    pub boss: Option<String>,
    /// Another client, who thinks a little less of you for every job you do for this one.
    #[serde(default)]
    pub rival: Option<String>,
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

/// One entry of `data/jobs/starts.ron`: a small ship, and the guided job that teaches its trade.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BeginAs {
    pub key: String,
    pub title: String,
    pub about: String,
    /// Key into `data/ships`.
    pub ship: String,
    pub ship_about: String,
    /// Key of the first job. Only whoever began this way is offered it.
    pub job: String,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub enum Danger {
    None,
    Low,
    Medium,
    High,
}

/// The 17 kinds of work.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Work {
    Racing,
    #[default]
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
    HiredSoldier,
    Passengers,
    MedicalRescue,
    Investigation,
}

impl Work {
    pub const ALL: [Work; 17] = [
        Work::Racing,
        Work::Hauling,
        Work::Courier,
        Work::Trading,
        Work::Surveying,
        Work::FuelSkimming,
        Work::Smuggling,
        Work::Mining,
        Work::Salvage,
        Work::Repair,
        Work::BountyHunting,
        Work::Escort,
        Work::Piracy,
        Work::HiredSoldier,
        Work::Passengers,
        Work::MedicalRescue,
        Work::Investigation,
    ];
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Grade {
    #[default]
    Beginner,
    Skilled,
    Veteran,
    Expert,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct JobDef {
    pub title: String,
    pub summary: String,
    #[serde(default)]
    pub work: Work,
    #[serde(default)]
    pub grade: Grade,
    /// Only open jobs are offered. A kind of work opens when it has ten tested variants and the
    /// server can report every fact it needs.
    #[serde(default)]
    pub open: bool,
    /// Ready to be tried, but offered only on a server that asks for it: see [`crate::Jobs::offer_trials`].
    #[serde(default)]
    pub trial: bool,
    /// Against the law. Shown only to players who ask for such work.
    #[serde(default)]
    pub illegal: bool,
    /// How far the client must trust you, 0 to 5.
    #[serde(default)]
    pub trust: u8,
    /// How many people it is meant for. One is always allowed.
    #[serde(default = "one")]
    pub crew: u8,
    /// Ships that suit it, best first. Keys into `data/ships`.
    #[serde(default)]
    pub ships: Vec<String>,
    pub client: String,
    pub danger: Danger,
    /// What the crates hold. Leave out for a job without crates.
    #[serde(default)]
    pub good: String,
    #[serde(default)]
    pub crates: u8,
    /// The crates appear at `from` when this step begins, for things found or made on the way. Optional
    /// steps just before it do not hold them back.
    #[serde(default)]
    pub crates_at_step: u8,
    /// Where the work begins and ends. Crates wait at `from` and are wanted at `to`.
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
    #[serde(default)]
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
    /// What the server puts in the world for this job, and takes away when it ends.
    #[serde(default)]
    pub setup: Vec<Prop>,
    /// What can go wrong, and what it costs.
    #[serde(default)]
    pub mishaps: Vec<Mishap>,
    /// Pay that depends on how well it was done, such as a race time.
    #[serde(default)]
    pub score: Option<Score>,
    pub steps: Vec<Step>,
}

fn one<T: From<u8>>() -> T {
    1.into()
}

#[derive(Clone, Debug, PartialEq, Eq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Prop {
    /// What goals and mishaps call it.
    pub tag: String,
    /// What it is, for the server to build: `raider_stoat`, `ice_rock`, `wreck_magpie`.
    pub what: String,
    /// The site it starts at.
    pub at: String,
    #[serde(default = "one")]
    pub count: u32,
}

/// Each time the server reports this, `loses` percent of the pay goes. With `ends`, the job fails.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Mishap {
    pub when: Verb,
    pub what: String,
    #[serde(default)]
    pub loses: u8,
    #[serde(default)]
    pub ends: bool,
    /// Told to the player before they accept.
    pub warning: String,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Score {
    /// Shown beside the number, with its unit: `Race time, seconds`.
    pub what: String,
    #[serde(default)]
    pub lower_is_better: bool,
    /// `(limit, percent of pay)`, best first. The first limit met decides.
    pub tiers: Vec<(u32, u8)>,
    /// Percent of pay when no tier is met or no score was ever reported.
    pub otherwise: u8,
    /// A race over several steps: its clock starts at the first point of the first of these and stops at the last
    /// point of the second. Without it, each step with points is timed by itself.
    #[serde(default)]
    pub clock: Option<(u8, u8)>,
}

impl Score {
    pub fn percent(&self, value: Option<u32>) -> u8 {
        let met = |limit: u32, v: u32| if self.lower_is_better { v <= limit } else { v >= limit };
        value.and_then(|v| self.tiers.iter().find(|t| met(t.0, v))).map_or(self.otherwise, |t| t.1)
    }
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
    /// May be skipped, for `worth` percent less pay. Only for `Do`.
    #[serde(default)]
    pub optional: bool,
    #[serde(default)]
    pub worth: u8,
}

/// Something the server can see a person do, or see happen. The job never trusts the client.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Verb {
    // People and places
    Talk,
    Reach,
    Report,
    // Finding out
    Scan,
    Find,
    Sample,
    Place,
    Compare,
    Accuse,
    // Flying
    Pass,
    Finish,
    /// Count is seconds.
    Hold,
    /// Count is kilograms.
    Scoop,
    /// Count is kilograms.
    Pump,
    // Hiding
    Hide,
    SlipPast,
    // Trade. Count is kilograms.
    Buy,
    Sell,
    Refine,
    // Hands and tools
    Secure,
    Heat,
    Crack,
    Cut,
    Isolate,
    Fit,
    Fix,
    Test,
    Stow,
    // Fighting
    Disable,
    Clamp,
    Breach,
    Clear,
    Take,
    Arrest,
    Repel,
    /// The thing being looked after got there.
    Arrive,
    /// Count is minutes at a post, a turret or a door.
    Guard,
    // Looking after people
    Board,
    Seat,
    Feed,
    Treat,
    Warm,
    Drop,
    // Mishaps
    Lose,
    Hurt,
    Kill,
    Shatter,
    Overheat,
    Spill,
    Break,
    Seen,
    Stray,
    Miss,
    Alarm,
}

/// What finishes a step. Once there are crates, only a ship carrying all of them counts. Without
/// crates it is the ship a crew member last sat down to fly.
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
    /// All crates handed over.
    Deliver,
    /// Verb, target and how many. The target is a tag from `setup`, a site, a good or a person.
    /// These count in any order, but the job cannot end before all that are not optional are done.
    /// In a player contract, 0 means the number the contract asks for.
    Do(Verb, String, u32),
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

/// The hand-written sites, and every place and spot that characters and residents know.
fn read_sites(data: &Path) -> Result<BTreeMap<String, Site>, ContentError> {
    #[derive(Deserialize)]
    struct SharedPlace {
        id: String,
        name: String,
        spots: Vec<String>,
    }
    let mut sites: BTreeMap<String, Site> = read(&data.join("jobs/sites.ron"))?;
    for p in read::<Vec<SharedPlace>>(&data.join("characters/setting/places.ron"))? {
        // Towers and ship facts call the big station `corrin`.
        let station = if p.id == "corrin_ring" { "corrin".to_owned() } else { p.id.clone() };
        for spot in &p.spots {
            let mut name = spot.replace('_', " ");
            name[..1].make_ascii_uppercase();
            let site = Site { name: format!("{name}, {}", p.name), station: station.clone() };
            sites.entry(format!("{}.{spot}", p.id)).or_insert(site);
        }
        sites.entry(p.id).or_insert(Site { name: p.name, station });
    }
    for o in crate::outposts::all() {
        sites.entry(o.scene.to_owned()).or_insert(Site { name: o.name.to_owned(), station: o.scene.to_owned() });
        // Where crates wait beside its pad: in spots.ron.
        sites.entry(format!("{}.pad", o.scene)).or_insert(Site { name: format!("Landing pad, {}", o.name), station: o.scene.to_owned() });
    }
    Ok(sites)
}

/// Worlds with air or clouds to fly in.
pub const BODIES: [&str; 4] = ["oru", "sill", "hale", "ondra"];

impl JobDef {
    /// The step that brings out the crates.
    pub fn crates_due(&self) -> u8 {
        let due = usize::from(self.crates_at_step).min(self.steps.len());
        self.steps[..due].iter().rposition(|s| !s.optional).map_or(0, |i| i as u8 + 1)
    }
}

fn yes() -> bool {
    true
}

impl Content {
    /// Whether a job begins and ends at the same port.
    pub fn at_one_port(&self, d: &JobDef) -> bool {
        let port = |site: &str| self.sites.get(site).map(|s| &s.station);
        port(&d.from) == port(&d.to)
    }
    /// What shops call the good in a crate.
    pub fn traded<'a>(&'a self, good: &'a str) -> &'a str {
        self.goods.get(good).and_then(|g| g.of.as_deref()).unwrap_or(good)
    }
    /// The crate a shop sells a good in: freight if there is any, otherwise its hand crate.
    pub fn freight<'a>(&'a self, good: &'a str) -> &'a str {
        self.goods.iter().find(|(_, g)| g.of.as_deref() == Some(good)).map_or(good, |(k, _)| k)
    }
    /// How long the sides of a crate of something are, metres.
    pub fn crate_edge(&self, good: &str) -> f64 {
        self.goods.get(good).map_or(0.6, |g| g.crate_edge_m)
    }

    /// `data` is the repository's `data` folder.
    pub fn load(data: &Path) -> Result<Self, ContentError> {
        let jobs_dir = data.join("jobs");
        let mut jobs = BTreeMap::new();
        for file in ron_files(&jobs_dir.join("board"))? {
            let key = file.file_stem().unwrap_or_default().to_string_lossy().into_owned();
            jobs.insert(key, read(&file)?);
        }
        for (key, job) in read_all::<JobDef>(&jobs_dir.join("work"))? {
            if jobs.insert(key.clone(), job).is_some() {
                return Err(ContentError(format!("job {key} is defined twice")));
            }
        }
        let people = ron_files(&data.join("characters"))?.iter().filter_map(|f| f.file_stem().map(|s| s.to_string_lossy().into_owned())).collect();
        let mut c = Self {
            goods: read_all(&data.join("goods"))?,
            sites: read_sites(data)?,
            spots: read(&jobs_dir.join("spots.ron"))?,
            clients: read(&jobs_dir.join("clients.ron"))?,
            new_player: read(&jobs_dir.join("new_player.ron"))?,
            starts: read(&jobs_dir.join("starts.ron"))?,
            lines: read_lines(&data.join("dialogue"))?,
            contracts: read(&jobs_dir.join("contracts.ron"))?,
            marks: read(&jobs_dir.join("marks.ron"))?,
            cases: read(&jobs_dir.join("cases.ron"))?,
            fights: read(&jobs_dir.join("fights.ron"))?,
            twists: read_all(&jobs_dir.join("twists"))?,
            people,
            jobs,
            rush: BTreeMap::new(),
            ports: Vec::new(),
        };
        let forms: crate::rush::Forms = read(&data.join("events/jobs.ron"))?;
        c.rush = forms.jobs(&c).map_err(ContentError)?;
        c.ports = forms.ports;
        for (key, twist) in &mut c.twists {
            let marks = std::mem::take(&mut twist.marks);
            if !marks.is_empty() && c.marks.insert(key.clone(), marks).is_some() {
                return Err(ContentError(format!("{key} has points in marks.ron and in twists")));
            }
        }
        // Asking the suspects is a step with points like any other.
        for (key, case) in &c.cases {
            c.marks.entry(key.clone()).or_default().extend(case.people(1, 2.0));
        }
        c.check().map_err(ContentError)?;
        Ok(c)
    }

    /// Every name must lead somewhere and every number must make sense.
    pub fn check(&self) -> Result<(), String> {
        if let Some(k) = self.spots.keys().find(|k| !self.sites.contains_key(*k)) {
            return Err(format!("spots.ron: unknown site {k}"));
        }
        let ports: Vec<&str> = self.sites.values().map(|s| s.station.as_str()).collect();
        for (key, g) in &self.goods {
            let sizes = g.crate_mass_kg > 0.0 && g.crate_edge_m > 0.0 && g.value >= 0;
            if !sizes || g.safe_knock < 0.0 || g.ruin_knock.partial_cmp(&g.safe_knock) != Some(std::cmp::Ordering::Greater) {
                return Err(format!("good {key}: impossible numbers"));
            }
        }
        for (key, c) in &self.clients {
            if c.credits < 0 || c.daily < 0 || c.boss.as_ref().is_some_and(|b| !self.people.contains(b)) {
                return Err(format!("client {key}: negative credits or an unknown boss"));
            }
        }
        let n = &self.new_player;
        if !self.sites.contains_key(&n.site) || !self.clients.contains_key(&n.port) || n.credits < 0 || n.landing_fine < 0 {
            return Err("new_player: unknown site or port, or a negative amount".into());
        }
        for (i, s) in self.starts.iter().enumerate() {
            let job = self.jobs.get(&s.job).filter(|d| d.once && d.paid_by_mint && d.after.is_none() && d.trust == 0 && d.deposit == 0);
            if job.is_none() || self.starts[..i].iter().any(|o| o.key == s.key || o.job == s.job) {
                return Err(format!("starts.ron: {}: needs a job of its own that is open to all, done once and paid with new money", s.key));
            }
        }
        for (key, c) in &self.clients {
            if c.rival.as_ref().is_some_and(|r| r == key || !self.clients.contains_key(r)) {
                return Err(format!("client {key}: `rival` names no other client"));
            }
        }
        // All at once, so that a writer sees every mistake.
        let wrong: Vec<String> = self.jobs.iter().chain(&self.rush).filter_map(|(key, j)| self.check_job(j, &ports).err().map(|why| format!("job {key}: {why}"))).collect();
        for (key, marks) in &self.marks {
            let def = self.jobs.get(key).ok_or_else(|| format!("marks.ron: unknown job {key}"))?;
            crate::marks::check(def, marks).map_err(|why| format!("marks.ron: {key}: {why}"))?;
        }
        for (key, twist) in &self.twists {
            let def = self.jobs.get(key).ok_or_else(|| format!("twists: unknown job {key}"))?;
            let marks = self.marks.get(key).map_or(&[][..], Vec::as_slice);
            twist.check(def, marks).map_err(|why| format!("twists: {key}: {why}"))?;
            if let Some((who, _)) = twist.choices.iter().flat_map(|c| &c.options).flat_map(|o| &o.thanks).find(|t| !self.clients.contains_key(&t.0)) {
                return Err(format!("twists: {key}: unknown client {who}"));
            }
        }
        for (key, fight) in &self.fights {
            let def = self.jobs.get(key).ok_or_else(|| format!("fights.ron: unknown job {key}"))?;
            fight.check(def).map_err(|why| format!("fights.ron: {key}: {why}"))?;
        }
        for (key, case) in &self.cases {
            let def = self.jobs.get(key).ok_or_else(|| format!("cases.ron: unknown job {key}"))?;
            case.check(def, &self.marks[key]).map_err(|why| format!("cases.ron: {key}: {why}"))?;
        }
        if !wrong.is_empty() {
            return Err(wrong.join("\n"));
        }
        for key in self.jobs.keys().chain(self.rush.keys()) {
            if self.contracts.contains_key(key) {
                return Err(format!("job {key}: also the name of a contract"));
            }
        }
        for (key, j) in &self.contracts {
            self.check_steps(j, true, &ports).map_err(|why| format!("contract {key}: {why}"))?;
        }
        let towers: BTreeSet<&str> = self
            .jobs
            .values()
            .filter(|j| j.open)
            .flat_map(|j| &j.steps)
            .filter_map(|s| if let Goal::Clearance(p) | Goal::Leave(p) | Goal::Land(p) = &s.goal { Some(p.as_str()) } else { None })
            .collect();
        for port in towers {
            for what in ["cleared", "queue", "too_fast", "landed", "fined"] {
                let id = format!("tower_{port}_{what}");
                if !self.lines.contains_key(&id) {
                    return Err(format!("missing line {id}"));
                }
            }
        }
        Ok(())
    }

    /// How someone began whose first job this is.
    pub fn begun_with(&self, job: &str) -> Option<&BeginAs> {
        self.starts.iter().find(|s| s.job == job)
    }

    /// The job or contract a signed job came from.
    pub fn def(&self, key: &str) -> Option<&JobDef> {
        self.jobs.get(key).or_else(|| self.rush.get(key)).or_else(|| self.contracts.get(key))
    }

    fn check_job(&self, j: &JobDef, ports: &[&str]) -> Result<(), String> {
        let bad = |why: &str| Err(why.to_owned());
        if !self.clients.contains_key(&j.client) {
            return bad("unknown client");
        }
        if (j.crates == 0) != j.good.is_empty() || (j.crates > 0 && !self.goods.contains_key(&j.good)) {
            return bad("needs both a known good and a number of crates, or neither");
        }
        if !self.sites.contains_key(&j.from) || !self.sites.contains_key(&j.to) || (j.crates > 0 && j.from == j.to) {
            return bad("unknown sites, or crates that go nowhere");
        }
        if j.after.as_ref().is_some_and(|a| !self.jobs.contains_key(a)) {
            return bad("`after` names no job");
        }
        if j.pay <= 0 || j.deposit < 0 || j.late_loses > 100 || j.damage_loses > 100 || j.trust > 5 || !(1..=12).contains(&j.crew) {
            return bad("impossible numbers");
        }
        if j.paid_by_mint && !j.once {
            return bad("only a `once` job may be paid with new money");
        }
        if j.late_loses > 0 && j.due_minutes.is_none() {
            return bad("`late_loses` needs `due_minutes`");
        }
        if j.expires_minutes.is_some_and(|e| e <= j.due_minutes.unwrap_or(0)) {
            return bad("expires before it is due");
        }
        self.check_steps(j, false, ports)
    }

    fn check_steps(&self, j: &JobDef, contract: bool, ports: &[&str]) -> Result<(), String> {
        let bad = |why: &str| Err(why.to_owned());
        let count = |g: &Goal| j.steps.iter().filter(|s| s.goal == *g).count();
        // A contract's crates are the poster's own, so the template does not number them.
        let cargo = j.crates > 0 || (contract && count(&Goal::Deliver) > 0);
        if count(&Goal::Load) != usize::from(cargo) || count(&Goal::Deliver) != usize::from(cargo) {
            return bad("needs exactly one Load and one Deliver step with crates, and none without");
        }
        let at = |g: Goal| j.steps.iter().position(|s| s.goal == g);
        if cargo && (at(Goal::Load) > at(Goal::Deliver) || Some(usize::from(j.crates_at_step)) > at(Goal::Load)) {
            return bad("crates must appear, be loaded and be delivered in that order");
        }
        let Some(last) = j.steps.last().filter(|_| j.steps.len() <= 50) else { return bad("needs 1 to 50 steps") };
        if last.optional || !matches!(last.goal, Goal::Deliver | Goal::Do(..)) {
            return bad("the last step must be Deliver or a Do that is not optional");
        }
        for p in &j.setup {
            if !self.sites.contains_key(&p.at) || p.count == 0 || p.what.is_empty() || j.setup.iter().filter(|q| q.tag == p.tag).count() > 1 {
                return Err(format!("setup {:?} has an unknown site, no count or a repeated tag", p.tag));
            }
        }
        let known = |t: &str| j.setup.iter().any(|p| p.tag == t) || self.sites.contains_key(t) || self.goods.contains_key(t) || self.people.contains(t) || contract;
        for s in &j.steps {
            let fine = match &s.goal {
                Goal::Enter(site) => self.sites.contains_key(site),
                Goal::Clearance(p) | Goal::Leave(p) | Goal::Land(p) => ports.contains(&p.as_str()),
                Goal::Air(body) => BODIES.contains(&body.as_str()),
                Goal::Do(_, target, n) => known(target) && (*n > 0 || contract),
                _ => true,
            };
            if !fine || s.say.as_ref().is_some_and(|l| !self.lines.contains_key(l)) {
                return Err(format!("step {:?} names an unknown place, target or line", s.title));
            }
            if (s.optional && !matches!(s.goal, Goal::Do(..))) || (s.worth > 0 && !s.optional) {
                return Err(format!("step {:?}: only a Do can be optional, and only optional steps have a worth", s.title));
            }
        }
        // Dock hands load what is too heavy to carry, and nobody hears of them strapping it down.
        let heavy = |t: &str| self.goods.get(t).is_some_and(|g| !g.by_hand);
        if let Some(s) = j.steps.iter().find(|s| matches!(&s.goal, Goal::Do(Verb::Stow, t, _) if heavy(t))) {
            return Err(format!("step {:?} asks a person to strap down what only dock hands can move", s.title));
        }
        for m in &j.mishaps {
            if !known(&m.what) || (m.loses == 0 && !m.ends) || m.loses > 100 || m.warning.is_empty() {
                return Err(format!("mishap {:?} {:?} has an unknown target, no effect or no warning", m.when, m.what));
            }
        }
        if let Some(s) = &j.score {
            let ordered = s.tiers.windows(2).all(|w| w[0].1 > w[1].1 && (if s.lower_is_better { w[0].0 < w[1].0 } else { w[0].0 > w[1].0 }));
            // The best result earns exactly the pay on the board.
            if s.tiers.first().is_none_or(|t| t.1 != 100) || !ordered || s.tiers.last().is_some_and(|t| t.1 <= s.otherwise) {
                return bad("score tiers must go from best to worst, starting at 100 percent");
            }
            if s.clock.is_some_and(|(first, last)| first >= last || usize::from(last) >= j.steps.len() || !s.lower_is_better) {
                return bad("a clock runs from one step to a later one of the same job, and less time is better");
            }
        }
        if j.steps.iter().map(|s| u32::from(s.worth)).sum::<u32>() > 90 {
            return bad("optional steps may be worth 90 percent together at most");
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
