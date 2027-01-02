//! Runs the real data files.

use std::{collections::BTreeSet, path::Path, sync::LazyLock};
use tl_residents::{
    cast::Deed,
    memory::OPINION_LIMIT,
    residents::{Doing, Supply, Talk, Where, DAY},
    story::{ChoiceError, Next, Notice, StoryRun, Verb},
    Library, Memories, Population, Story,
};

static LIBRARY: LazyLock<Library> = LazyLock::new(|| {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    Library::load(&data).unwrap_or_else(|e| panic!("data problems:\n{e}"))
});

const PLAYER: u128 = 7;

#[test]
fn data_is_complete_and_consistent() {
    assert!((38..=45).contains(&LIBRARY.characters.len()), "about 40 characters");
    assert_eq!(LIBRARY.stories.len(), 6);
    let jobs: BTreeSet<_> = LIBRARY.stories.values().map(|s| s.job).collect();
    let people: BTreeSet<_> = LIBRARY.stories.values().map(|s| &s.person).collect();
    assert_eq!((jobs.len(), people.len()), (6, 6), "each story has its own job and person");
    for name in ["rosa", "vex", "bek", "oda", "dace"] {
        assert!(LIBRARY.characters[name].from_artifact);
    }
}

#[test]
fn bad_data_is_reported() {
    let mut story = LIBRARY.stories["marrow"].clone();
    story.beats[2].place = "nowhere".into();
    story.beats[3].next = Next::To("noodles".into());
    let mut errors = Vec::new();
    story.routes(&mut errors);
    assert!(errors.iter().any(|e| e.contains("leads back to itself")), "{errors:?}");
}

/// Plays the given options and returns everything that happened.
fn play(story: &Story, choices: &[String]) -> (StoryRun, Vec<Notice>) {
    let (mut run, mut all) = StoryRun::start(story);
    let mut choices = choices.iter();
    while run.ended.is_none() {
        let goal = story.beat(&run.beat).expect("beat exists").goal.clone();
        assert_eq!(run.did(story, goal.0, "something else", 1), []);
        for _ in 0..goal.2 {
            // Failing and reconnecting at any point must cost nothing.
            let before = run.clone();
            assert!(!run.failed(story).is_empty());
            assert!(!run.resume(story).is_empty());
            assert_eq!(run, before);
            all.extend(run.did(story, goal.0, &goal.1, 1));
        }
        if run.asking {
            assert_eq!(run.choose(story, "no such thing", 0), Err(ChoiceError::NoSuchOption));
            // A save in the middle of a question comes back the same.
            run = ron::from_str(&ron::to_string(&run).unwrap()).unwrap();
            all.extend(run.choose(story, choices.next().unwrap(), i64::MAX).unwrap());
        }
    }
    assert_eq!(choices.next(), None);
    (run, all)
}

#[test]
fn every_route_through_every_story_can_be_finished() {
    let mut played = 0;
    for story in LIBRARY.stories.values() {
        for route in story.routes(&mut Vec::new()) {
            let (mut run, notices) = play(story, &route.choices);
            played += 1;
            assert_eq!(run.ended.as_ref(), Some(&route.ending));
            let count = |f: fn(&Notice) -> bool| notices.iter().filter(|n| f(n)).count();
            assert_eq!(count(|n| matches!(n, Notice::Ended { .. })), 1);
            assert!(count(|n| matches!(n, Notice::Remember { .. })) > 0, "somebody remembers");
            // Nothing more can be squeezed out of a finished story, least of all money.
            assert_eq!(run.did(story, Verb::Talk, &story.person, 1), []);
            assert_eq!(run.choose(story, &route.choices[0], i64::MAX), Err(ChoiceError::NothingAsked));
            let keys: Vec<_> = notices
                .iter()
                .filter_map(|n| if let Notice::Pay { key, .. } = n { Some(key) } else { None })
                .collect();
            assert_eq!(keys.len(), keys.iter().collect::<BTreeSet<_>>().len(), "each payment has its own key");
            let final_pay = notices.iter().any(|n| matches!(n, Notice::Pay { key, .. } if key.ends_with("/pay")));
            assert_eq!(final_pay, !route.facts.contains("let_go"), "no bounty for a man you let go");
        }
    }
    assert!(played >= 50, "played {played} routes");
}

#[test]
fn an_option_you_cannot_afford_changes_nothing() {
    let story = &LIBRARY.stories["marrow"];
    let (mut run, _) = StoryRun::start(story);
    while !run.asking {
        let goal = story.beat(&run.beat).unwrap().goal.clone();
        run.did(story, goal.0, &goal.1, goal.2);
    }
    let before = run.clone();
    assert_eq!(run.choose(story, "pay", 1199), Err(ChoiceError::CannotAfford));
    assert_eq!(run, before);
    let paid = run.choose(story, "pay", 1200).unwrap();
    assert!(matches!(&paid[0], Notice::Pay { money, .. } if money.credits == 1200 && money.to == "magda"));
}

#[test]
fn rosa_and_vex_bring_up_what_you_did() {
    let mut memories = Memories::default();
    let (rosa, vex) = (&LIBRARY.characters["rosa"], &LIBRARY.characters["vex"]);
    assert!(rosa.greet.contains(memories.greeting(PLAYER, rosa, 1)));

    assert!(memories.remember(PLAYER, rosa, Deed::Crashed, 1, 100));
    assert!(!memories.remember(PLAYER, rosa, Deed::Crashed, 1, 100), "the same report counts once");
    assert!(memories.remember(PLAYER, vex, Deed::Rescued, 2, 101));
    assert_eq!(memories.greeting(PLAYER, rosa, 2), rosa.recall_line(Deed::Crashed).unwrap());
    assert_eq!(memories.greeting(PLAYER, vex, 2), vex.recall_line(Deed::Rescued).unwrap());
    // Said once, then not every time you walk past.
    assert!(rosa.greet.contains(memories.greeting(PLAYER, rosa, 2)));
    assert!(vex.warm.contains(memories.greeting(PLAYER, vex, 2)));
    // Another player is a stranger.
    assert!(vex.greet.contains(memories.greeting(8, vex, 2)));

    for i in 0..50 {
        memories.remember(PLAYER, rosa, Deed::Lied, 3, 200 + i);
    }
    let known = memories.of(PLAYER, "rosa").unwrap();
    assert_eq!(known.opinion, -OPINION_LIMIT);
    assert!(known.deeds.len() <= 16);
    assert_eq!(memories.greeting(PLAYER, rosa, 3), rosa.recall_line(Deed::Lied).unwrap());
    assert!(rosa.cold.contains(memories.greeting(PLAYER, rosa, 3)));
    memories.forget_player(PLAYER);
    assert!(memories.of(PLAYER, "rosa").is_none());
}

#[test]
fn everyone_can_recall_what_they_care_about() {
    for c in LIBRARY.characters.values() {
        for deed in &c.likes {
            assert!(c.opinion_of(*deed) > 0, "{} likes {deed:?}", c.id);
        }
        for deed in &c.dislikes {
            assert!(c.opinion_of(*deed) < 0, "{} dislikes {deed:?}", c.id);
        }
    }
}

#[test]
fn five_thousand_people_each_have_a_home_a_job_and_a_boss_or_ship() {
    let setting = &LIBRARY.setting;
    let town = Population::new(setting, 1);
    assert_eq!(town.people().len(), 5000);
    for r in town.people() {
        let job = r.job(setting);
        assert_eq!(job.boss.is_some(), r.ship(setting).is_none());
        assert!(!town.name(setting, r).is_empty());
    }
    assert_eq!(town.people(), Population::new(setting, 1).people());
    assert_ne!(town.people(), Population::new(setting, 2).people());
}

#[test]
fn days_have_work_sleep_and_evenings_and_nobody_teleports() {
    let setting = &LIBRARY.setting;
    let town = Population::new(setting, 3);
    for r in town.people().iter().step_by(37) {
        let (mut asleep, mut busy, mut out) = (0, 0, 0);
        let mut last = town.whereabouts(setting, r, 0);
        for minute in 1..=7 * DAY {
            let now = town.whereabouts(setting, r, minute);
            match &now {
                Where::At { doing: Doing::Asleep, .. } => asleep += 1,
                Where::At { doing: Doing::Out, .. } => out += 1,
                Where::At { doing: Doing::Working, .. } | Where::Flying { .. } => busy += 1,
                _ => {}
            }
            // Changing place always goes through a flight that starts and ends in the right spots.
            match (&last, &now) {
                (Where::At { place: a, .. }, Where::At { place: b, .. }) => assert_eq!(a, b),
                (Where::At { place, .. }, Where::Flying { from, along, .. }) => assert!(place == from && *along < 0.01),
                (Where::Flying { to, along, .. }, Where::At { place, .. }) => assert!(place == to && *along > 0.99),
                (Where::Flying { along: a, .. }, Where::Flying { along: b, .. }) => assert!(b > a),
            }
            last = now;
        }
        assert_eq!(asleep, 7 * 8 * 60, "eight hours a night");
        assert_eq!(busy, 6 * u64::from(r.job(setting).hours) * 60, "six days on, one off");
        assert!(out > 60);
    }
}

#[test]
fn only_nearby_people_get_bodies() {
    let setting = &LIBRARY.setting;
    let town = Population::new(setting, 4);
    let now: Vec<_> = town.near(setting, "vantry", Some("port"), 10 * 60, 40).map(|(r, _)| r.id).collect();
    assert_eq!(now.len(), 40);
    let soon: Vec<_> = town.near(setting, "vantry", Some("port"), 10 * 60 + 1, 40).map(|(r, _)| r.id).collect();
    let stayed = now.iter().filter(|id| soon.contains(id)).count();
    assert!(stayed >= 36, "{stayed} of 40 still there a minute later");
    assert_eq!(town.near(setting, "patience", None, 0, 40).count(), 0);
    for hour in 0..24 {
        assert!(town.near(setting, "vantry", None, hour * 60, 40).count() == 40, "Vantry is never empty");
    }
}

#[test]
fn a_long_shortage_empties_a_place_and_nobody_is_lost() {
    let setting = &LIBRARY.setting;
    let mut town = Population::new(setting, 5);
    let start = town.count_at(setting, "sill_camp");
    let mut supply = Supply::default();
    for day in 0..5 {
        assert_eq!(town.day(setting, day, &supply), [], "nobody leaves a good place");
    }
    supply.set("sill_camp", "food", 0.1);
    for day in 5..11 {
        assert_eq!(town.day(setting, day, &supply), [], "people put up with it for a while");
    }
    let r = *town.people().iter().find(|r| r.place(setting).id == "sill_camp").unwrap();
    let said: BTreeSet<_> = (0..20).map(|h| &town.small_talk(setting, &r, &Talk { minute: h * 60, at: "sill_camp/strip", supply: &supply, events: &[] }).id).collect();
    assert!(said.iter().any(|id| id.starts_with("res_food")));
    let moved: usize = (11..30).map(|day| town.day(setting, day, &supply).len()).sum();
    assert!(moved > start as usize / 2);
    assert_eq!(town.count_at(setting, "sill_camp"), start - moved as u32);
    assert!(town.output(setting, "ice_cutter") < 0.5, "less ice gets cut");
    assert!(town.output(setting, "grower") > 0.9);
    assert_eq!(town.people().len(), 5000);
    for place in &setting.places {
        assert!(town.count_at(setting, &place.id) <= place.home.as_ref().map_or(0, |h| h.room));
    }
    let saved = town.save(setting);
    let text = ron::to_string(&saved).unwrap();
    let back = Population::load(setting, &ron::from_str(&text).unwrap());
    assert_eq!(back.people(), town.people());
}

#[test]
fn when_everywhere_is_short_nobody_has_anywhere_to_go() {
    let setting = &LIBRARY.setting;
    let mut town = Population::new(setting, 6);
    let mut supply = Supply::default();
    for place in &setting.places {
        supply.set(&place.id, "drinking_water", f64::NAN);
    }
    for day in 0..40 {
        assert_eq!(town.day(setting, day, &supply), []);
    }
    assert!(town.people().iter().all(|r| r.mood == 0));
}

/// Not a pass mark, a measurement: `cargo test --release -p tl-residents -- --ignored --nocapture`.
#[test]
#[ignore]
fn cost() {
    let setting = &LIBRARY.setting;
    let mut town = Population::new(setting, 9);
    let clock = std::time::Instant::now();
    let found: usize = (0..1000).map(|m| town.near(setting, "vantry", Some("ice_bar"), m, 9999).count()).sum();
    println!("one full search of 5,000 people: {:?} ({found} found in all)", clock.elapsed() / 1000);
    let clock = std::time::Instant::now();
    let up: usize = (0..1000).map(|m| tl_residents::crowd::Awake::at(&town, setting, m).count("vantry/ice_bar")).sum();
    println!("who is up at every spot, once a minute: {:?} ({up} at the bar in all)", clock.elapsed() / 1000);
    let clock = std::time::Instant::now();
    (0..100).for_each(|d| drop(town.day(setting, d, &Supply::default())));
    println!("one simulated day: {:?}", clock.elapsed() / 100);
}

/// A world from before the outposts had people gets them too, and nobody is lost or copied.
#[test]
fn an_old_save_gets_people_for_new_homes_from_the_crowded_towns() {
    let new = LIBRARY.setting.clone();
    let mut old = new.clone();
    let since = old.places.iter().position(|p| p.id == "ostrell_canyon_fort").unwrap();
    old.places.truncate(since);
    for p in &mut old.places {
        let home = p.home.as_mut();
        match (p.id.as_str(), home) {
            ("vantry", Some(h)) => h.residents = 2150,
            ("corrin_ring", Some(h)) => h.residents = 900,
            _ => {}
        }
    }
    let saved = Population::new(&old, 3).save(&old);
    let town = Population::load(&new, &saved);
    assert_eq!(town.people().len(), 5000);
    for p in &new.places {
        let Some(home) = &p.home else { continue };
        assert_eq!(town.count_at(&new, &p.id), home.residents, "{}", p.id);
    }
    // And once there they stay.
    let again = Population::load(&new, &town.save(&new));
    assert_eq!(again.people(), town.people());
}
