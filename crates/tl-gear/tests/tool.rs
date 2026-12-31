use tl_core::TICK_DT;
use tl_gear::tool::*;

fn aim(kind: TargetKind, distance: f64) -> Option<Target> {
    Some(Target { id: 7, kind, distance })
}

fn on(head: HeadKind) -> (ToolSpec, ToolState) {
    let spec = ToolSpec::builtin();
    let state = ToolState { head, ..ToolState::full(&spec) };
    (spec, state)
}

const USE: ToolInput = ToolInput { using: true, select: None };

/// Hold the trigger until something other than progress comes back. Returns seconds and the event.
fn hold(spec: &ToolSpec, state: &mut ToolState, target: Option<Target>) -> (f64, ToolEvent) {
    for tick in 1..3000 {
        for event in step(spec, state, &USE, target, 1.0, &[], TICK_DT) {
            if !matches!(event, ToolEvent::Progress { .. }) {
                return (tick as f64 * TICK_DT, event);
            }
        }
    }
    panic!("never finished");
}

#[test]
fn six_heads_and_three_work_on_the_first_day() {
    let spec = ToolSpec::builtin();
    assert_eq!(spec.heads.len(), 6);
    let open: Vec<_> = spec.heads.iter().filter(|h| h.opens.is_none()).map(|h| h.kind).collect();
    assert_eq!(open, [HeadKind::Beam, HeadKind::Patch, HeadKind::Scan]);
}

#[test]
fn a_suit_tear_takes_ten_seconds() {
    let (spec, mut tool) = on(HeadKind::Patch);
    let (seconds, event) = hold(&spec, &mut tool, aim(TargetKind::SuitTear, 0.5));
    assert_eq!(event, ToolEvent::Patched { target: 7 });
    assert!((seconds - 10.0).abs() < 1e-6, "{seconds}");
    assert_eq!(tool.filler, spec.filler - 1);
}

#[test]
fn letting_go_or_looking_away_starts_the_patch_again() {
    let (spec, mut tool) = on(HeadKind::Patch);
    for _ in 0..200 {
        step(&spec, &mut tool, &USE, aim(TargetKind::SuitTear, 0.5), 1.0, &[], TICK_DT);
    }
    step(&spec, &mut tool, &ToolInput::default(), None, 1.0, &[], TICK_DT);
    let (seconds, _) = hold(&spec, &mut tool, aim(TargetKind::SuitTear, 0.5));
    assert!(seconds > 9.9);
}

#[test]
fn one_pull_makes_one_patch() {
    let (spec, mut tool) = on(HeadKind::Patch);
    let target = aim(TargetKind::HullHole, 1.0);
    hold(&spec, &mut tool, target);
    for _ in 0..900 {
        assert!(step(&spec, &mut tool, &USE, target, 1.0, &[], TICK_DT).is_empty());
    }
    assert_eq!(tool.filler, spec.filler - 3);
}

#[test]
fn beam_lifts_less_in_gravity() {
    let (spec, mut tool) = on(HeadKind::Beam);
    let heavy = aim(TargetKind::Loose { mass_kg: 1000.0 }, 2.0);
    let refused = step(&spec, &mut tool, &USE, heavy, 1.0, &[], TICK_DT);
    assert_eq!(refused, [ToolEvent::Refused(ToolRefusal::TooHeavy)]);
    let held = step(&spec, &mut tool, &USE, heavy, 0.0, &[], TICK_DT);
    assert!(matches!(held[..], [ToolEvent::Hold { target: 7, .. }]));
}

#[test]
fn refuses_what_it_should() {
    let (spec, mut tool) = on(HeadKind::Beam);
    let near = TargetKind::Loose { mass_kg: 10.0 };
    let ask = |tool: &mut ToolState, target| step(&spec, tool, &USE, target, 1.0, &[], TICK_DT);
    assert_eq!(ask(&mut tool, None), [ToolEvent::Refused(ToolRefusal::NothingThere)]);
    assert_eq!(ask(&mut tool, aim(near, 4.1)), [ToolEvent::Refused(ToolRefusal::TooFar)]);
    assert_eq!(ask(&mut tool, aim(near, f64::NAN)), [ToolEvent::Refused(ToolRefusal::TooFar)]);
    assert_eq!(ask(&mut tool, aim(TargetKind::Fixed, 1.0)), [ToolEvent::Refused(ToolRefusal::WrongHead)]);
    tool.charge = 0.0;
    assert_eq!(ask(&mut tool, aim(near, 1.0)), [ToolEvent::Refused(ToolRefusal::NoCharge)]);
    tool.recharge(&spec, 1e9);
    assert_eq!(tool.charge, spec.cell);
    tool.head = HeadKind::Patch;
    tool.filler = 0;
    assert_eq!(ask(&mut tool, aim(TargetKind::SuitTear, 1.0)), [ToolEvent::Refused(ToolRefusal::NoFiller)]);
}

#[test]
fn later_heads_open_with_their_jobs() {
    let (spec, mut tool) = on(HeadKind::Drill);
    let rock = aim(TargetKind::Fixed, 1.0);
    let shut = step(&spec, &mut tool, &USE, rock, 1.0, &[], TICK_DT);
    assert_eq!(shut, [ToolEvent::Refused(ToolRefusal::NotOpen)]);
    let open = step(&spec, &mut tool, &USE, rock, 1.0, &[JobKind::Mining], TICK_DT);
    assert!(matches!(open[..], [ToolEvent::Drilled { .. }]));
}

#[test]
fn drum_stops_before_the_head_works() {
    let (spec, mut tool) = on(HeadKind::Beam);
    let input = ToolInput { using: true, select: Some(HeadKind::Scan) };
    let mut seen = Vec::new();
    for _ in 0..90 {
        seen.extend(step(&spec, &mut tool, &input, aim(TargetKind::Fixed, 5.0), 1.0, &[], TICK_DT));
    }
    assert_eq!(seen[0], ToolEvent::HeadTurning(HeadKind::Scan));
    assert_eq!(seen[1], ToolEvent::HeadReady(HeadKind::Scan));
    assert_eq!(seen.last(), Some(&ToolEvent::Scanned { target: 7 }));
}
