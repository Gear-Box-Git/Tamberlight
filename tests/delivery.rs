//! The milestone 1 delivery, played by bots against the stand-in server. Same scenarios will run
//! against `tl-server` when it can host a delivery.

use tl_bots::{run::{run, Report, Scenario}, sim_link::Quality, stand_in::{Bug, CrashAt}};

const BAD: Quality = Quality { delay_ms: 150.0, jitter_ms: 30.0, loss: 0.03 };
const WORSE: Quality = Quality { delay_ms: 200.0, jitter_ms: 60.0, loss: 0.05 };

fn clean(s: Scenario) -> Report {
    let r = run(&s);
    assert!(r.faults.is_empty(), "{s:?}\n{:#?}", r.faults);
    assert_eq!(r.deliveries, s.players as u64 * s.deliveries_each);
    r
}

#[test]
fn one_hundred_deliveries_in_a_row() {
    clean(Scenario { deliveries_each: 100, ..Default::default() });
}

#[test]
fn one_hundred_in_a_row_at_150_ms_and_3_percent_loss() {
    clean(Scenario { deliveries_each: 100, line: BAD, ..Default::default() });
}

#[test]
fn four_players_on_a_worse_line_with_cuts() {
    let r = clean(Scenario { players: 4, deliveries_each: 5, line: WORSE, cut_every_s: 40.0, ..Default::default() });
    assert!(r.cuts > 20, "only {} cuts", r.cuts);
}

/// Seed 4 once hit the pad with its gear up, because the line dropped in the last metres.
#[test]
fn a_cut_line_during_landing_does_not_raise_the_gear() {
    clean(Scenario { players: 4, deliveries_each: 25, line: WORSE, cut_every_s: 30.0, seed: 4, ..Default::default() });
}

/// Every save, killed just before and just after it reaches the disk.
fn crash_sweep(bug: Bug) -> Vec<Report> {
    let s = Scenario { line: BAD, bug, ..Default::default() };
    let saves = run(&s).saves;
    let at = (0..saves).flat_map(|save| [false, true].map(|after| CrashAt { save, after }));
    at.map(|c| run(&Scenario { crash_at: Some(c), ..s })).collect()
}

#[test]
fn killing_the_server_at_any_save_loses_nothing() {
    let all = crash_sweep(Bug::None);
    assert!(all.len() > 50);
    for r in all {
        assert!(r.faults.is_empty() && r.crashes == 1 && r.deliveries == 1, "{r:#?}");
    }
}

#[test]
fn killing_the_server_between_saves_loses_nothing() {
    let s = Scenario { line: BAD, ..Default::default() };
    let ticks = (clean(s).seconds * 30.0) as u64;
    for kill in (5..ticks).step_by(97) {
        assert_eq!(clean(Scenario { kill_tick: Some(kill), ..s }).crashes, 1);
    }
}

/// The checks are worth something only if they notice a broken server.
#[test]
fn each_planted_bug_is_noticed() {
    for (bug, sign) in [(Bug::PaysBeforeClosing, "credits for"), (Bug::CopiesCrate, "in 2 places"), (Bug::DropsCrate, "is lost")] {
        assert!(run(&Scenario { bug, ..Default::default() }).faults.is_empty(), "{bug:?} should need a crash to show");
        let faults: Vec<String> = crash_sweep(bug).into_iter().flat_map(|r| r.faults).collect();
        assert!(faults.iter().any(|f| f.contains(sign)), "{bug:?} not noticed: {faults:?}");
    }
    for (bug, sign) in [(Bug::PaysNothing, "balance went from"), (Bug::DoorStuck, "stuck")] {
        let faults = run(&Scenario { bug, ..Default::default() }).faults;
        assert!(faults.iter().any(|f| f.contains(sign)), "{bug:?} not noticed: {faults:?}");
    }
}
