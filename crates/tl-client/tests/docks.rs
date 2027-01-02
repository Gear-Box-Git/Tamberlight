//! What a player at a docking port sees. A file of its own, because outposts are switched on for the
//! whole program.

use glam::DVec3;
use serde_json::{json, Value};
use tl_client::{doors::Ships, nav::Nav, pilot::Pilot, view::View};
use tl_core::{msg::*, ship::PilotInput, EntityId, FrameId, Pose, Tick, Velocity};
use tl_flight::{Dock, ShipSpec, ShipState};
use tl_sim::{dock_target, ports, step_ship, AllDoors};
use tl_world::World;

const SHIP: EntityId = EntityId(1);

fn picket() -> (Dock, u16) {
    tl_world::set_outposts(true);
    let FrameId::Body(id) = ports()[0].pose.frame else { panic!() };
    (dock_target(&ports()[0], &ShipSpec::tern()).unwrap(), id)
}

fn seen(pose: Pose) -> View {
    let mut v = View::default();
    v.spawn(EntityState { id: SHIP, pose, vel: Velocity::default(), ship: None, person: None }, Tick(0));
    v.heard(Tick(0));
    v.centre_on(SHIP);
    v
}

#[test]
fn the_landing_guide_leads_her_door_to_the_port() {
    let (d, id) = picket();
    let berth = Pose { frame: FrameId::Body(id), pos: d.berth(), rot: d.attitude() };
    let shown = |nav: &Nav, pose: Pose| -> Value {
        let mut out = json!({});
        nav.show(&seen(pose), SHIP, Some("tern"), &mut out);
        out
    };
    let mut nav = Nav::default();
    assert_eq!(shown(&nav, berth)["tower"], json!(id), "nobody to call");
    let tower = |line| GameEvent::Tower { station: id, line };
    nav.asked(id, None);
    nav.hear(&tower(TowerLine::Cleared { pad: 0 }));
    let out = shown(&nav, Pose { pos: d.berth() + d.out * 40.0, ..berth })["landing"].clone();
    let near = |key: &str, want: f64| assert!((out[key].as_f64().unwrap() - want).abs() < 0.01, "{key} in {out}");
    near("distance", 40.0);
    near("height", 0.0);
    near("side", 0.0);
    assert_eq!((&out["dock"], &out["leaving"]), (&json!(true), &json!(false)));
    nav.hear(&tower(TowerLine::Landed));
    assert_eq!(shown(&nav, berth)["landing"]["state"], "landed");
    nav.hear(&tower(TowerLine::Cleared { pad: 0 }));
    assert_eq!(shown(&nav, berth)["landing"]["leaving"], true);

    // And the steps of that door stay in.
    let mut ships = Ships::default();
    ships.hear(&ToClient::Spawn { id: SHIP, item: None, kind: EntityKind::Ship { model: "tern".into(), paint: Default::default() }, pose: berth });
    assert_eq!(ships.aboard(&seen(berth))[0].docked(), Some("door_side"));
    assert_eq!(ships.aboard(&seen(Pose { pos: berth.pos + DVec3::Y, ..berth }))[0].docked(), None);
}

/// The client is six ticks ahead of the server all the way in, and is never corrected.
#[test]
fn docking_is_foreseen() {
    let (d, id) = picket();
    let (world, spec, doors) = (World::current(), ShipSpec::tern(), AllDoors::default());
    let mut truth = ShipState::new(Pose { frame: FrameId::Body(id), pos: d.berth() + d.out * 4.0, rot: d.attitude() }, &spec);
    truth.docking = Some(d);
    let mut me = Pilot::new(SHIP, "tern", truth.clone(), None);
    let mut input = PilotInput::default();
    input.assists.autoland = true;
    let mut history = vec![];
    for t in 1..=30 * 25u64 {
        step_ship(&mut truth, &input, &spec, &world, &doors, Tick(t));
        history.push(truth.clone());
        me.predict(Tick(t), input, &doors);
        assert_eq!(*me.state(), truth, "tick {t}");
        if t > 6 {
            me.correct(Tick(t - 6), history[t as usize - 7].clone(), None, &doors);
        }
    }
    assert!(truth.held && me.state().held);
}
