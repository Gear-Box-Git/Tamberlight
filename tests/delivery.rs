//! Jobs played by bots on the stand-in server, with the game's real job and money rules. The same
//! scenarios will run against `tl-server` when it can host a delivery.

use std::thread;
use tl_bots::{bot::Habit, run::{run, Report, Scenario}, sim_link::Quality, stand_in::Bug};
use tl_ledger::Fault;

const BAD: Quality = Quality { delay_ms: 150.0, jitter_ms: 30.0, loss: 0.03 };
const WORSE: Quality = Quality { delay_ms: 200.0, jitter_ms: 60.0, loss: 0.05 };

fn run_all(scenarios: Vec<Scenario>) -> Vec<(Scenario, Report)> {
    let part = scenarios.len().div_ceil(4).max(1);
    thread::scope(|t| {
        let parts: Vec<_> = scenarios.chunks(part).map(|c| t.spawn(|| c.iter().map(|s| (*s, run(s))).collect::<Vec<_>>())).collect();
        parts.into_iter().flat_map(|p| p.join().unwrap()).collect()
    })
}

fn clean(scenarios: Vec<Scenario>) -> Vec<(Scenario, Report)> {
    let all = run_all(scenarios);
    for (s, r) in &all {
        assert!(r.faults.is_empty(), "{s:?}\n{:#?}", r.faults);
        assert_eq!(r.jobs, s.players as u64 * s.jobs_each);
    }
    all
}

fn hundred_new_players(line: Quality) -> Vec<Scenario> {
    (0..100).map(|seed| Scenario { line, seed, ..Default::default() }).collect()
}

#[test]
fn one_hundred_new_players_finish_the_first_delivery() {
    clean(hundred_new_players(Quality::GOOD));
}

#[test]
fn one_hundred_finish_at_150_ms_and_3_percent_loss() {
    clean(hundred_new_players(BAD));
}

#[test]
fn four_players_do_five_jobs_each_on_a_worse_line_with_cuts() {
    let all = clean((1..=4).map(|seed| Scenario { players: 4, jobs_each: 5, line: WORSE, cut_every_s: 40.0, seed, ..Default::default() }).collect());
    assert!(all.iter().all(|(_, r)| r.cuts > 20));
}

#[test]
fn steps_out_of_order_and_giving_up_still_end_in_the_right_pay() {
    let habits = [Habit::SitsFirst, Habit::AcceptsLate, Habit::AbandonsCarrying, Habit::AbandonsFlying];
    let lines = [Quality::GOOD, BAD];
    clean(habits.into_iter().flat_map(|habit| lines.map(|line| Scenario { habit, line, ..Default::default() })).collect());
}

/// Every save, failing just before and just after it reaches the disk, or saved with the answer lost.
fn fault_sweep(s: Scenario) -> Vec<Scenario> {
    let saves = run(&s).saves;
    let faults = [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply];
    (0..saves).flat_map(|n| faults.map(|f| Scenario { disk_fault: Some((n, f)), ..s })).collect()
}

#[test]
fn a_disk_fault_at_any_save_loses_nothing() {
    for habit in [Habit::DoesAsTold, Habit::AbandonsFlying] {
        let all = clean(fault_sweep(Scenario { line: BAD, habit, ..Default::default() }));
        assert!(all.len() > 90, "{}", all.len());
        for (s, r) in all {
            let restarts = (s.disk_fault.unwrap().1 != Fault::LostReply) as u32;
            assert_eq!(r.crashes, restarts, "{s:?}");
        }
    }
}

#[test]
fn killing_the_server_between_saves_loses_nothing() {
    let s = Scenario { line: BAD, ..Default::default() };
    let ticks = (run(&s).seconds * 30.0) as u64 - 200;
    let all = clean((5..ticks).step_by(97).map(|t| Scenario { kill_tick: Some(t), ..s }).collect());
    assert!(all.iter().all(|(_, r)| r.crashes == 1));
}

/// The checks are worth something only if they notice a broken server.
#[test]
fn each_planted_bug_is_noticed() {
    let restart = Some(2000);
    for (bug, kill_tick, sign) in [
        (Bug::PaysTwice, None, "where its jobs come to"),
        (Bug::SilentPay, None, "is shown"),
        (Bug::CopiesCrates, restart, "twice"),
        (Bug::ForgetsCrates, restart, "stuck"),
        (Bug::DoorStuck, None, "stuck"),
    ] {
        let faults = run(&Scenario { bug, kill_tick, ..Default::default() }).faults;
        assert!(faults.iter().any(|f| f.contains(sign)), "{bug:?} not noticed: {faults:?}");
    }
}
