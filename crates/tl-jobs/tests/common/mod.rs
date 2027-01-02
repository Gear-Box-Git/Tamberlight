#![allow(dead_code)]
use std::path::Path;
use tl_core::{AccountId, ItemId, TxId};
use tl_jobs::*;
use tl_ledger::{derive_id, Ledger, MemoryStorage, Outcome};

pub const ANN: AccountId = AccountId(1000);
pub const BOB: AccountId = AccountId(1001);

pub fn content() -> Content {
    static ONCE: std::sync::OnceLock<Content> = std::sync::OnceLock::new();
    let load = || {
        // Another folder while writing jobs: see data/jobs/README.md.
        let data = std::env::var_os("TL_DATA").map_or_else(|| Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data"), Into::into);
        let mut c = Content::load(&data).unwrap();
        // A round number, so that bonds and shares of it are easy to follow. Not what tea is worth in the game.
        c.goods.get_mut("tea_and_coffee").unwrap().value = 30;
        c
    };
    ONCE.get_or_init(load).clone()
}
pub fn open(disk: &MemoryStorage) -> Result<Jobs<MemoryStorage>, JobError> {
    let mut j = Jobs::open(Ledger::open(disk.clone())?, content())?;
    j.offer_all(true);
    Ok(j)
}
pub fn fresh() -> (MemoryStorage, Jobs<MemoryStorage>) {
    let disk = MemoryStorage::new();
    let j = open(&disk).unwrap();
    (disk, j)
}
/// The game's jobs and two that only tests use.
pub fn with_test_jobs() -> Content {
    let mut c = content();
    let more: std::collections::BTreeMap<String, JobDef> = ron::Options::default().with_default_extension(ron::extensions::Extensions::IMPLICIT_SOME).from_str(include_str!("test_jobs.ron")).unwrap();
    c.jobs.extend(more);
    c
}
/// A request id, as the server makes them: the same words always name the same request.
pub fn ctx(name: &str) -> Ctx {
    Ctx::new(TxId(derive_id(name, &[])), 1_000)
}
pub fn offer(j: &Jobs<MemoryStorage>, who: AccountId, def: &str) -> u64 {
    j.offers(who).into_iter().find(|o| o.def == def).unwrap_or_else(|| panic!("{def} is not on offer")).id
}
pub fn accept(j: &mut Jobs<MemoryStorage>, who: AccountId, def: &str) -> Job {
    let id = offer(j, who, def);
    j.accept(ctx(&format!("accept {who:?} {def} {id}")), who, id, 1, &[]).unwrap();
    j.job(id).unwrap().clone()
}

/// Plays one job from acceptance to payment the way the server would drive it. Every step looks at
/// the saved state first, so it can be started again at any point after a crash.
pub fn play(j: &mut Jobs<MemoryStorage>, who: AccountId, def: &str) -> Result<(), JobError> {
    let ship = j.new_player(who)?;
    let count = |j: &Jobs<MemoryStorage>| j.player(who).map_or(0, |p| p.done.get(def).copied().unwrap_or(0));
    if count(j) > 0 {
        return Ok(());
    }
    let open = j.jobs_of(who).find(|x| x.def == def).map(|x| x.id);
    let id = match open {
        Some(id) => id,
        None => {
            let id = offer(j, who, def);
            j.accept(ctx(&format!("play accept {id}")), who, id, 1, &[])?;
            id
        }
    };
    let steps = j.content().jobs[def].steps.clone();
    let best = j.content().jobs[def].score.as_ref().map(|s| s.tiers[0].0);
    if let Some(v) = best {
        j.score(ctx(&format!("play score {id}")), id, v)?;
    }
    // Every pilot sits down to fly, whether or not the job asks for it.
    if j.job(id).is_some_and(|x| x.crates.is_empty()) {
        j.report(Fact::Sat { who, ship })?;
    }
    while let Some(job) = j.job(id).cloned() {
        let stage = usize::from(job.stage);
        match &steps[stage].goal {
            Goal::Enter(site) => j.report(Fact::Entered { who, site })?,
            Goal::Sit => j.report(Fact::Sat { who, ship })?,
            Goal::Clearance(station) => j.report(Fact::Cleared { ship, station })?,
            Goal::Leave(station) => j.report(Fact::Left { ship, station })?,
            Goal::Burn => j.report(Fact::Burning { ship })?,
            Goal::Air(body) => j.report(Fact::InAir { ship, body })?,
            Goal::Land(station) => j.report(Fact::Landed { ship, station })?,
            Goal::Do(verb, target, n) => {
                j.did(ctx(&format!("play {id} {stage}")), who, Some(id), *verb, target, *n)?;
            }
            Goal::Load => {
                for c in &job.crates {
                    if j.ledger().holder(*c).unwrap().place != tl_ledger::Place::Ship(ship) {
                        carry(j, who, *c, "load", |j, x| j.load(x, who, *c, ship, 24))?;
                    }
                }
            }
            Goal::Deliver => {
                for c in job.waiting().collect::<Vec<_>>() {
                    carry(j, who, c, "deliver", |j, x| j.set_down(x, who, c, Some(&job.to)))?;
                }
            }
        }
        if let Some(after) = j.job(id) {
            assert!(usize::from(after.stage) > stage, "{def}: {:?} did not finish its step", steps[stage].goal);
        }
    }
    assert_eq!(count(j), 1);
    Ok(())
}

fn carry(
    j: &mut Jobs<MemoryStorage>,
    who: AccountId,
    c: ItemId,
    what: &str,
    put: impl Fn(&mut Jobs<MemoryStorage>, Ctx) -> Result<Outcome, JobError>,
) -> Result<(), JobError> {
    j.pick_up(ctx(&format!("{what} up {c:?}")), who, c)?;
    put(j, ctx(&format!("{what} down {c:?}")))?;
    Ok(())
}
