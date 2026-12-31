//! Rules for the content itself: enough variants of each kind of work, and all of them fit to show.
mod common;
use common::content;
use std::collections::{BTreeMap, BTreeSet};
use tl_jobs::*;

const SHIPS: [&str; 21] = [
    "pick", "drudge", "slow_lorry", "stoat", "mastiff", "patience", "fry", "conger", "shoal", "wren", "tern", "gannet", "linnet", "evensong", "nocturne", "arc_44", "relay", "meridian", "stray", "magpie",
    "commons",
];

fn by_work() -> BTreeMap<Work, Vec<(String, JobDef)>> {
    let mut all: BTreeMap<Work, Vec<(String, JobDef)>> = BTreeMap::new();
    for (key, d) in content().jobs {
        all.entry(d.work).or_default().push((key, d));
    }
    all
}

#[test]
fn every_kind_of_work_has_ten_variants_from_beginner_to_expert() {
    let all = by_work();
    let mut wrong = Vec::new();
    for work in Work::ALL {
        let jobs = all.get(&work).map(Vec::as_slice).unwrap_or_default();
        let mut must = |ok: bool, what: &str| if !ok { wrong.push(format!("{work:?} {what}")) };
        must(jobs.len() >= 10, "needs 10 variants");
        // What people earn in each grade, on average.
        let mean = |g: Grade| {
            let pay: Vec<i64> = jobs.iter().filter(|(_, d)| d.grade == g).map(|(_, d)| d.pay / i64::from(d.crew)).collect();
            pay.iter().sum::<i64>().checked_div(pay.len() as i64).unwrap_or(0)
        };
        let ladder = [Grade::Beginner, Grade::Skilled, Grade::Veteran, Grade::Expert].map(mean);
        must(ladder[0] > 0 && ladder.windows(2).all(|w| w[0] < w[1]), &format!("needs every grade, each paid better than the last: {ladder:?}"));
        // Different goals, not one errand with new names: no two may ask for the same list of deeds.
        let plans: BTreeSet<String> = jobs.iter().map(|(_, d)| format!("{:?}", d.steps.iter().map(|s| &s.goal).collect::<Vec<_>>())).collect();
        must(plans.len() == jobs.len(), "has two jobs with the same steps");
        must(jobs.iter().any(|(_, d)| d.trust == 0 && d.crew == 1 && d.ships.iter().any(|s| s == "tern")), "cannot be tried alone in a Tern");
    }
    assert!(wrong.is_empty(), "\n{}", wrong.join("\n"));
}

#[test]
fn job_text_is_short_and_plain() {
    let c = content();
    let mut titles = BTreeSet::new();
    for (key, d) in c.jobs.iter().chain(&c.contracts) {
        assert!(titles.insert(d.title.clone()), "{key}: the title is used twice");
        let mut all = vec![(&d.title, 40), (&d.summary, 200)];
        all.extend(d.steps.iter().flat_map(|s| [(&s.title, 48), (&s.hint, 110)]));
        all.extend(d.mishaps.iter().map(|m| (&m.warning, 110)));
        for (text, most) in all {
            let n = text.chars().count();
            assert!(n > 0 && n <= most, "{key}: {n} characters, at most {most}: {text}");
            assert!(!text.contains(['—', '–', '→', ';', '!']) && !text.contains(" - "), "{key}: no dashes, arrows, semicolons or shouting: {text}");
        }
        for s in &d.ships {
            assert!(SHIPS.contains(&s.as_str()), "{key}: no ship called {s}");
        }
    }
}

/// An investigation must not give its answer away in the files a player could read.
#[test]
fn cases_do_not_name_the_guilty() {
    for (key, d) in content().jobs.iter().filter(|(_, d)| d.work == Work::Investigation) {
        for s in &d.steps {
            if let Goal::Do(Verb::Accuse, who, _) = &s.goal {
                assert_eq!(who, "culprit", "{key}: accuse `culprit`, whom the server picks");
            }
        }
        assert!(d.setup.iter().any(|p| p.tag == "culprit") && d.setup.iter().any(|p| p.tag == "innocent"), "{key}: needs a `culprit` and at least one `innocent`");
        assert!(d.mishaps.iter().any(|m| m.when == Verb::Accuse && m.what == "innocent"), "{key}: a wrong accusation must cost something");
    }
}

#[test]
fn unlawful_work_is_marked() {
    for (key, d) in &content().jobs {
        let must = matches!(d.work, Work::Smuggling | Work::Piracy);
        assert!(!must || d.illegal, "{key}: must say it is illegal");
    }
}
