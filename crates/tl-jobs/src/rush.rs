//! Work that is on the boards only while an event is on: see `data/events` and `tl-server/src/events.rs`. And
//! work about a wreck, for as long as she lies there: see `tl-server/src/wrecks.rs`.
//! Both ends make the same jobs from the same forms, so only the key crosses the network.

use crate::{Content, Danger, Goal, JobDef, Prop, Step, Verb, Work};
use serde::Deserialize;
use std::collections::BTreeMap;

/// `data/events/jobs.ron`.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Forms {
    pub ports: Vec<Port>,
    load: Load,
    forms: BTreeMap<String, Form>,
    wrecks: Wrecks,
}

/// The job of bringing in a wreck, for each port and each ship that raiders fly.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Wrecks {
    title: String,
    summary: String,
    /// By key in `data/ships`: what people call her, and the pay besides the prize money.
    ships: BTreeMap<String, (String, i64)>,
}

/// What the steps of a wreck's job call her.
pub const WRECK: &str = "wreck";

/// A port that events can be at.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Port {
    /// Key in `data/market/places.ron`.
    pub place: String,
    pub name: String,
    /// Where its goods come and go.
    pub site: String,
    /// Who pays for the work, and who thinks better of those who helped.
    pub client: String,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Load {
    worth: i64,
    least: i64,
    most: i64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
enum Way {
    /// From the other port to where the event is.
    In,
    Out,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Form {
    way: Way,
    pay: i64,
    goods: Vec<String>,
    title: String,
    summary: String,
}

pub fn key(kind: &str, place: &str, good: &str) -> String {
    format!("{kind}_{place}_{good}")
}

impl Forms {
    /// A job for each form, port and good.
    pub(crate) fn jobs(&self, c: &Content) -> Result<BTreeMap<String, JobDef>, String> {
        let mut out = BTreeMap::new();
        for p in &self.ports {
            let other = self.ports.iter().find(|o| o.place != p.place).ok_or("events/jobs.ron: needs two ports")?;
            if !c.sites.contains_key(&p.site) || !c.clients.contains_key(&p.client) {
                return Err(format!("events/jobs.ron: {} has an unknown site or client", p.place));
            }
            for (kind, f) in &self.forms {
                for good in &f.goods {
                    out.insert(key(kind, &p.place, good), self.job(c, f, p, other, good)?);
                }
            }
            for (model, (name, pay)) in &self.wrecks.ships {
                out.insert(key(WRECK, &p.place, model), self.wrecks.job(p, name, *pay));
            }
        }
        Ok(out)
    }

    fn job(&self, c: &Content, f: &Form, at: &Port, other: &Port, good: &str) -> Result<JobDef, String> {
        let unknown = || format!("events/jobs.ron: {good} is not sold by the tonne");
        let name = &c.goods.get(good).ok_or_else(unknown)?.name;
        let freight = c.goods.get(c.freight(good)).filter(|g| !g.by_hand && g.crate_mass_kg == 1000.0).ok_or_else(unknown)?;
        let tonnes = (self.load.worth / freight.value.max(1)).clamp(self.load.least, self.load.most);
        let (from, to) = if f.way == Way::In { (other, at) } else { (at, other) };
        let port = |p: &Port| c.sites[&p.site].station.clone();
        let low = name.to_lowercase();
        let words = |text: &str, good: &str| text.replace("{place}", &at.name).replace("{other}", &other.name).replace("{tonnes}", &tonnes.to_string()).replace("{good}", good);
        let kg = tonnes as u32 * 1000;
        Ok(JobDef {
            title: words(&f.title, name),
            summary: words(&f.summary, &low),
            from: from.site.clone(),
            to: to.site.clone(),
            steps: vec![
                step(Goal::Do(Verb::Buy, good.into(), kg), format!("Buy {tonnes} tonnes of {low}"), "At the job board press Buy and sell, and have it put in your ship."),
                step(Goal::Leave(port(from)), format!("Leave {}", from.name), "Call the tower, then lift off."),
                step(Goal::Land(port(to)), format!("Land at {}", to.name), "Call the tower for a pad and put the gear down."),
                step(Goal::Do(Verb::Sell, good.into(), kg), format!("Sell it at {}", to.name), "At the job board press Buy and sell, then choose What you have."),
            ],
            ..plain(at, Work::Trading, f.pay)
        })
    }
}

impl Wrecks {
    fn job(&self, at: &Port, name: &str, pay: i64) -> JobDef {
        let words = |text: &str| text.replace("{place}", &at.name).replace("{ship}", name);
        let deed = |verb| Goal::Do(verb, WRECK.into(), 1);
        JobDef {
            title: words(&self.title),
            summary: words(&self.summary),
            // She is there already.
            setup: vec![Prop { tag: WRECK.into(), what: key(WRECK, &at.place, name), at: at.site.clone(), count: 1 }],
            steps: vec![
                step(deed(Verb::Reach), format!("Find the wrecked {name}"), "Lift off and fly to the marker. She lies still, so slow down in good time."),
                step(deed(Verb::Clamp), "Clamp on to her".into(), "Mark her as your target, come close and slow, then clamp on."),
                step(deed(Verb::Take), "Sit down at her controls".into(), "Float across, cut her door if it is locked, and go to her cockpit. What is in her hold is yours."),
                step(deed(Verb::Arrive), "Bring her to a port".into(), "Keep her on your clamps and fly up to the port, or let go and land her yourself. The prize money is paid as well."),
            ],
            ..plain(at, Work::Salvage, pay)
        }
    }
}

fn step(goal: Goal, title: String, hint: &str) -> Step {
    Step { goal, title, hint: hint.into(), say: None, optional: false, worth: 0 }
}

/// A job for this port's client, without words or steps, that begins and ends there.
fn plain(at: &Port, work: Work, pay: i64) -> JobDef {
    JobDef {
        title: String::new(),
        summary: String::new(),
        work,
        grade: Default::default(),
        open: false,
        trial: false,
        illegal: false,
        trust: 0,
        crew: 1,
        ships: vec!["tern".into()],
        client: at.client.clone(),
        danger: Danger::Low,
        good: String::new(),
        crates: 0,
        crates_at_step: 0,
        from: at.site.clone(),
        to: at.site.clone(),
        pay,
        deposit: 0,
        due_minutes: None,
        late_loses: 0,
        damage_loses: 0,
        expires_minutes: Some(240),
        once: false,
        after: None,
        paid_by_mint: false,
        setup: vec![],
        mishaps: vec![],
        score: None,
        steps: vec![],
    }
}
